# Databricks notebook source
# DBTITLE 1,Title
# MAGIC %md
# MAGIC # DataSentinel Scheduled Monitoring
# MAGIC
# MAGIC Job entry point: installs the SQL connector, adds the app source to the path,
# MAGIC and runs every monitoring schedule that is due (runs, rule checks, alerts,
# MAGIC next-run advance, alert emails when SMTP is configured).

# COMMAND ----------

# DBTITLE 1,Install SQL connector
# MAGIC %pip install --quiet databricks-sql-connector

# COMMAND ----------

# DBTITLE 1,Run due monitoring schedules
import sys

APP_SRC = '/Workspace/Users/alexyee.1421@gmail.com/DataSentinel'
if APP_SRC not in sys.path:
    sys.path.insert(0, APP_SRC)

from monitoring.scheduler import run_due

results = run_due()
print(f'DataSentinel scheduled monitoring: {len(results)} schedule(s) processed')
for r in results:
    print(r)