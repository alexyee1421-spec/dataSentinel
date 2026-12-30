# Databricks notebook source
# MAGIC %md
# MAGIC # DataSentinel | Phase 4.1 — Metadata Database
# MAGIC Creates empty Delta tables without replacing existing tables. Run in order.
# MAGIC Connection configuration must contain only non-secret metadata or secret references.
# MAGIC IDs are application-generated UUIDs; relationships and ownership must be enforced by the application.

# COMMAND ----------
CATALOG = "workspace"
SCHEMA = "datasentinel"
DB = f"`{CATALOG}`.`{SCHEMA}`"
spark.sql(f"DESCRIBE SCHEMA {DB}").show(truncate=False)
print("Target:", DB)

# COMMAND ----------
TABLES = {'users': 'user_id STRING NOT NULL, email STRING NOT NULL, display_name STRING, role STRING, is_active '
          'BOOLEAN, created_at TIMESTAMP, last_login_at TIMESTAMP',
 'data_sources': 'source_id STRING NOT NULL, user_id STRING NOT NULL, source_name STRING, source_type '
                 'STRING, connection_config STRING, status STRING, created_at TIMESTAMP, updated_at '
                 'TIMESTAMP',
 'datasets': 'dataset_id STRING NOT NULL, source_id STRING NOT NULL, catalog_name STRING, schema_name '
             'STRING, table_name STRING, status STRING, created_at TIMESTAMP',
 'quality_rules': 'rule_id STRING NOT NULL, dataset_id STRING NOT NULL, rule_name STRING, rule_type STRING, '
                  'column_name STRING, parameters_json STRING, threshold DOUBLE, severity STRING, is_active '
                  'BOOLEAN, created_at TIMESTAMP',
 'monitoring_schedules': 'schedule_id STRING NOT NULL, dataset_id STRING NOT NULL, trigger_type STRING, '
                         'cron_expression STRING, timezone STRING, is_active BOOLEAN, next_run_at TIMESTAMP, '
                         'created_at TIMESTAMP',
 'monitoring_runs': 'run_id STRING NOT NULL, dataset_id STRING NOT NULL, schedule_id STRING, trigger_type '
                    'STRING, status STRING, started_at TIMESTAMP, completed_at TIMESTAMP, row_count BIGINT, '
                    'checks_total BIGINT, checks_passed BIGINT, checks_failed BIGINT, health_score DOUBLE, '
                    'error_message STRING',
 'quality_results': 'result_id STRING NOT NULL, run_id STRING NOT NULL, rule_id STRING NOT NULL, status '
                    'STRING, observed_value DOUBLE, threshold DOUBLE, failed_rows BIGINT, details_json '
                    'STRING, checked_at TIMESTAMP',
 'profiling_results': 'profile_id STRING NOT NULL, run_id STRING NOT NULL, column_name STRING, data_type '
                      'STRING, row_count BIGINT, null_count BIGINT, distinct_count BIGINT, statistics_json '
                      'STRING, profiled_at TIMESTAMP',
 'drift_results': 'drift_id STRING NOT NULL, run_id STRING NOT NULL, baseline_run_id STRING, drift_type '
                  'STRING, column_name STRING, drift_score DOUBLE, severity STRING, details_json STRING, '
                  'detected_at TIMESTAMP',
 'alerts': 'alert_id STRING NOT NULL, run_id STRING NOT NULL, dataset_id STRING NOT NULL, severity STRING, '
           'title STRING, description STRING, status STRING, detected_at TIMESTAMP, resolved_at TIMESTAMP',
 'reports': 'report_id STRING NOT NULL, run_id STRING NOT NULL, user_id STRING, report_name STRING, '
            'file_path STRING, format STRING, status STRING, created_at TIMESTAMP',
 'email_recipients': 'recipient_id STRING NOT NULL, user_id STRING NOT NULL, dataset_id STRING, email STRING '
                     'NOT NULL, is_active BOOLEAN, created_at TIMESTAMP',
 'notification_logs': 'notification_id STRING NOT NULL, report_id STRING, recipient_id STRING, '
                      'recipient_email STRING, status STRING, error_message STRING, attempted_at TIMESTAMP, '
                      'sent_at TIMESTAMP',
 'ai_recommendations': 'recommendation_id STRING NOT NULL, alert_id STRING, run_id STRING NOT NULL, '
                       'root_cause STRING, recommendation STRING, severity STRING, status STRING, created_at '
                       'TIMESTAMP',
 'chat_history': 'message_id STRING NOT NULL, conversation_id STRING NOT NULL, user_id STRING NOT NULL, '
                 'dataset_id STRING, message_role STRING, content STRING, created_at TIMESTAMP',
 'user_settings': 'user_id STRING NOT NULL, timezone STRING, email_notifications BOOLEAN, preferences_json '
                  'STRING, updated_at TIMESTAMP',
 'audit_logs': 'audit_id STRING NOT NULL, user_id STRING, action STRING, resource_type STRING, resource_id '
               'STRING, status STRING, details_json STRING, created_at TIMESTAMP'}

# COMMAND ----------
creation_errors = {}
for name, columns in TABLES.items():
    try:
        spark.sql(f"CREATE TABLE IF NOT EXISTS {DB}.`{name}` ({columns}) USING DELTA")
        print(f"READY: {name}")
    except Exception as exc:
        creation_errors[name] = str(exc)
        print(f"FAILED: {name}: {exc}")

# COMMAND ----------
# Verify actual column names, types, nullability and Delta provider.
results = []
for name, definition in TABLES.items():
    try:
        expected = [(p.split()[0], p.split()[1].lower(), "NOT NULL" not in p.upper()) for p in map(str.strip, definition.split(","))]
        actual = [(f.name, f.dataType.simpleString(), f.nullable) for f in spark.table(f"{DB}.`{name}`").schema.fields]
        provider = spark.sql(f"DESCRIBE DETAIL {DB}.`{name}`").first()["format"]
        ok = expected == actual and provider.lower() == "delta" and name not in creation_errors
        results.append((name, "PASS" if ok else "FAIL", "Schema and Delta format verified" if ok else "Existing schema differs, provider differs, or creation failed; inspect before changing"))
    except Exception as exc:
        results.append((name, "FAIL", str(exc)[:500]))
validation = spark.createDataFrame(results, ["table_name", "status", "details"])
display(validation)
passed = sum(r[1] == "PASS" for r in results)
print(f"Validated: {passed}/{len(TABLES)}")
if passed != len(TABLES):
    raise RuntimeError("Metadata validation incomplete. Review failed rows; do not drop existing tables.")
print("PHASE 4.1 — METADATA DATABASE VALIDATED")
