"""Internal metadata SQL service. Never expose raw SQL to users or AI."""
import os
import time
import random
from databricks.sql.exc import ServerOperationError
from contextlib import contextmanager
from databricks import sql
from databricks.sdk.core import Config

COLUMNS = {'users': ['user_id',
           'email',
           'display_name',
           'role',
           'is_active',
           'created_at',
           'last_login_at'],
 'data_sources': ['source_id',
                  'user_id',
                  'source_name',
                  'source_type',
                  'connection_config',
                  'status',
                  'created_at',
                  'updated_at'],
 'datasets': ['dataset_id',
              'source_id',
              'catalog_name',
              'schema_name',
              'table_name',
              'status',
              'created_at'],
 'quality_rules': ['rule_id',
                   'dataset_id',
                   'rule_name',
                   'rule_type',
                   'column_name',
                   'parameters_json',
                   'threshold',
                   'severity',
                   'is_active',
                   'created_at'],
 'monitoring_schedules': ['schedule_id',
                          'dataset_id',
                          'trigger_type',
                          'cron_expression',
                          'timezone',
                          'is_active',
                          'next_run_at',
                          'created_at',
                           'watermark_value'],
 'monitoring_runs': ['run_id',
                     'dataset_id',
                     'schedule_id',
                     'trigger_type',
                     'status',
                     'started_at',
                     'completed_at',
                     'row_count',
                     'checks_total',
                     'checks_passed',
                     'checks_failed',
                     'health_score',
                     'error_message'],
 'quality_results': ['result_id',
                     'run_id',
                     'rule_id',
                     'status',
                     'observed_value',
                     'threshold',
                     'failed_rows',
                     'details_json',
                     'checked_at'],
 'profiling_results': ['profile_id',
                       'run_id',
                       'column_name',
                       'data_type',
                       'row_count',
                       'null_count',
                       'distinct_count',
                       'statistics_json',
                       'profiled_at'],
 'drift_results': ['drift_id',
                   'run_id',
                   'baseline_run_id',
                   'drift_type',
                   'column_name',
                   'drift_score',
                   'severity',
                   'details_json',
                   'detected_at'],
 'alerts': ['alert_id',
            'run_id',
            'dataset_id',
            'severity',
            'title',
            'description',
            'status',
            'detected_at',
            'resolved_at'],
 'reports': ['report_id',
             'run_id',
             'user_id',
             'report_name',
             'file_path',
             'format',
             'status',
             'created_at'],
 'email_recipients': ['recipient_id',
                      'user_id',
                      'dataset_id',
                      'email',
                      'is_active',
                      'created_at'],
 'notification_logs': ['notification_id',
                       'report_id',
                       'recipient_id',
                       'recipient_email',
                       'status',
                       'error_message',
                       'attempted_at',
                       'sent_at'],
 'ai_recommendations': ['recommendation_id',
                        'alert_id',
                        'run_id',
                        'root_cause',
                        'recommendation',
                        'severity',
                        'status',
                        'created_at'],
 'chat_history': ['message_id',
                  'conversation_id',
                  'user_id',
                  'dataset_id',
                  'message_role',
                  'content',
                  'created_at'],
 'user_settings': ['user_id',
                   'timezone',
                   'email_notifications',
                   'preferences_json',
                   'updated_at'],
 'audit_logs': ['audit_id',
                'user_id',
                'action',
                'resource_type',
                'resource_id',
                'status',
                'details_json',
                'created_at']}

class DatabaseService:
    def __init__(self, http_path=None):
        self.http_path = http_path or os.getenv("DATABRICKS_HTTP_PATH") or "/sql/1.0/warehouses/26f849266b4f6c54"

    @contextmanager
    def connection(self):
        cfg = Config()
        with sql.connect(server_hostname=cfg.host.removeprefix("https://").rstrip("/"),
                         http_path=self.http_path,
                         credentials_provider=lambda: cfg.authenticate) as conn:
            yield conn

    @staticmethod
    def table(name):
        if name not in COLUMNS:
            raise ValueError("Unknown metadata table")
        return f"`workspace`.`datasentinel`.`{name}`"

    @staticmethod
    def column(table, name):
        if name not in COLUMNS[table]:
            raise ValueError("Unknown metadata column")
        return f"`{name}`"

    def query(self, statement, parameters=()):
        with self.connection() as conn, conn.cursor() as cur:
            cur.execute(statement, tuple(parameters))
            names = [d[0] for d in cur.description]
            return [dict(zip(names, row)) for row in cur.fetchall()]

    def execute(self, statement, parameters=()):
        # Retry only explicit Delta transaction conflicts, not ambiguous network failures.
        for attempt in range(4):
            try:
                with self.connection() as conn, conn.cursor() as cur:
                    cur.execute(statement, tuple(parameters))
                return
            except ServerOperationError as exc:
                if "DELTA_CONCURRENT_APPEND" not in str(exc) or attempt == 3:
                    raise
                time.sleep(0.5 * 2**attempt + random.uniform(0, 0.4))

    def validate(self):
        results = []
        for name, columns in COLUMNS.items():
            try:
                rows = self.query(f"DESCRIBE TABLE {self.table(name)}")
                actual = [r["col_name"] for r in rows[:len(columns)]]
                self.query(f"SELECT * FROM {self.table(name)} LIMIT 0")
                results.append({"table": name, "status": "PASS" if actual == columns else "FAIL"})
            except Exception as exc:
                results.append({"table": name, "status": "FAIL", "error_type": type(exc).__name__})
        return results
