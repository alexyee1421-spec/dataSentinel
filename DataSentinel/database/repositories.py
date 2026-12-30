"""Owner-scoped repositories. Construct only with a verified server-side user ID.
Internal monitoring workers must use separately authorized service operations.
"""
from uuid import uuid4
from datetime import datetime, timezone
from .database_service import DatabaseService, COLUMNS

# Ownership paths for all metadata tables. No user-supplied SQL identifiers.
OWNERSHIP = {
    "users": (), "data_sources": (), "user_settings": (), "audit_logs": (),
    "chat_history": (), "email_recipients": (),
    "datasets": (("source_id", "data_sources", "source_id"),),
    "quality_rules": (("dataset_id", "datasets", "dataset_id"),),
    "monitoring_schedules": (("dataset_id", "datasets", "dataset_id"),),
    "monitoring_runs": (("dataset_id", "datasets", "dataset_id"),),
    "quality_results": (("run_id", "monitoring_runs", "run_id"),),
    "profiling_results": (("run_id", "monitoring_runs", "run_id"),),
    "drift_results": (("run_id", "monitoring_runs", "run_id"),),
    "alerts": (("run_id", "monitoring_runs", "run_id"),),
    "reports": (("run_id", "monitoring_runs", "run_id"),),
    "notification_logs": (("report_id", "reports", "report_id"),),
    "ai_recommendations": (("run_id", "monitoring_runs", "run_id"),),
}
# Only user-configurable entities are writable here. Results/audit are worker-owned.
WRITABLE = {
    "data_sources": {"source_name", "source_type", "connection_config", "status"},
    "datasets": {"catalog_name", "schema_name", "table_name", "status"},
    "quality_rules": {"rule_name", "rule_type", "column_name", "parameters_json", "threshold", "severity", "is_active"},
    "monitoring_schedules": {"trigger_type", "cron_expression", "timezone", "is_active", "next_run_at"},
    "email_recipients": {"email", "is_active"},
    "user_settings": {"timezone", "email_notifications", "preferences_json"},
}
PARENTS = {"datasets": ("source_id", "data_sources"), "quality_rules": ("dataset_id", "datasets"), "monitoring_schedules": ("dataset_id", "datasets")}

def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)

class Repositories:
    def __init__(self, verified_user_id, db=None):
        if not isinstance(verified_user_id, str) or not verified_user_id.strip():
            raise PermissionError("Verified user identity required")
        self.user_id = verified_user_id
        self.db = db or DatabaseService()

    def _scope(self, table, alias="t", depth=0):
        path = OWNERSHIP[table]
        if not path:
            return f"{alias}.`user_id` = ?"
        fk, parent, pk = path[0]
        a = f"p{depth}"
        return f"EXISTS (SELECT 1 FROM {self.db.table(parent)} {a} WHERE {a}.`{pk}` = {alias}.`{fk}` AND {self._scope(parent, a, depth+1)})"

    def list(self, table, limit=100):
        if type(limit) is not int or not 1 <= limit <= 1000:
            raise ValueError("Limit must be 1–1000")
        return self.db.query(f"SELECT t.* FROM {self.db.table(table)} t WHERE {self._scope(table)} LIMIT {limit}", (self.user_id,))

    def get(self, table, record_id):
        pk = COLUMNS[table][0]
        rows = self.db.query(f"SELECT t.* FROM {self.db.table(table)} t WHERE t.`{pk}` = ? AND {self._scope(table)} LIMIT 2", (record_id, self.user_id))
        if len(rows) > 1:
            raise RuntimeError("Duplicate metadata identifier")
        return rows[0] if rows else None

    def _active(self):
        user = self.get("users", self.user_id)
        if not user or user.get("is_active") is not True:
            raise PermissionError("Active registered user required")

    def _values(self, table, values):
        if table not in WRITABLE or not values or set(values) - WRITABLE[table]:
            raise ValueError("Unsupported write or fields")
        return dict(values)

    def create(self, table, values, parent_id=None):
        self._active()
        data = self._values(table, values)
        if table == "user_settings":
            raise ValueError("Use save_settings")
        pk = COLUMNS[table][0]
        record_id = str(uuid4())
        data[pk] = record_id
        if table in PARENTS:
            fk, parent = PARENTS[table]
            if not parent_id or not self.get(parent, parent_id):
                raise PermissionError("Parent not accessible")
            data[fk] = parent_id
        else:
            data["user_id"] = self.user_id
        if "created_at" in COLUMNS[table]: data["created_at"] = now()
        if "updated_at" in COLUMNS[table]: data["updated_at"] = now()
        fields = ", ".join(self.db.column(table, k) for k in data)
        markers = ", ".join("?" for _ in data)
        self.db.execute(f"INSERT INTO {self.db.table(table)} ({fields}) VALUES ({markers})", tuple(data.values()))
        return record_id

    def update(self, table, record_id, values):
        self._active()
        data = self._values(table, values)
        if table == "user_settings": raise ValueError("Use save_settings")
        if not self.get(table, record_id): raise PermissionError("Record not accessible")
        if "updated_at" in COLUMNS[table]: data["updated_at"] = now()
        assignments = ", ".join(f"{self.db.column(table,k)} = ?" for k in data)
        pk = COLUMNS[table][0]
        self.db.execute(f"UPDATE {self.db.table(table)} AS t SET {assignments} WHERE t.`{pk}` = ? AND {self._scope(table)}", (*data.values(), record_id, self.user_id))
        return self.get(table, record_id)

    def delete(self, table, record_id):
        # Logical deletion preserves historical relationships.
        if table in ("data_sources", "datasets"):
            return self.update(table, record_id, {"status": "Inactive"})
        if table in ("quality_rules", "monitoring_schedules", "email_recipients"):
            return self.update(table, record_id, {"is_active": False})
        raise ValueError("Deletion not supported for this table")

    def save_settings(self, values):
        self._active()
        data = self._values("user_settings", values)
        data["updated_at"] = now()
        data["user_id"] = self.user_id
        select = ", ".join(f"? AS `{k}`" for k in data)
        updates = ", ".join(f"t.`{k}` = s.`{k}`" for k in data if k != "user_id")
        fields = ", ".join(f"`{k}`" for k in data)
        vals = ", ".join(f"s.`{k}`" for k in data)
        self.db.execute(f"MERGE INTO {self.db.table('user_settings')} t USING (SELECT {select}) s ON t.user_id = s.user_id WHEN MATCHED THEN UPDATE SET {updates} WHEN NOT MATCHED THEN INSERT ({fields}) VALUES ({vals})", tuple(data.values()))
        return self.get("user_settings", self.user_id)
