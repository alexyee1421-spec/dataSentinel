# DataSentinel — deployment
Preserves the 17 existing metadata tables. Do not drop or recreate them. Deploy this folder as a Databricks App, with the existing warehouse resource (Can use), USE CATALOG/SCHEMA and SELECT/MODIFY on metadata tables; SELECT on approved source tables. App access must be restricted to trusted users. The service principal is shared; approved schemas and job IDs are administrator-wide, not per-user Unity Catalog entitlements.

1. Back up the existing app folder. Extract and upload this folder with hidden .streamlit configuration.
2. Review app.yaml: warehouse HTTP path and approved schemas. Keep the metadata schema excluded.
3. For Grok configure XAI_API_KEY as a Databricks Apps secret resource, not plaintext. Set XAI_MODEL to an available model ID in your xAI account. API credits/billing may be required. Only send authorized monitoring metadata. No raw-data SQL agent is implemented.
4. Optional DATASENTINEL_JOB_IDS comma-separated approved job IDs, grant Can view on those jobs. This displays live job runs, not historical pipeline telemetry persistence.
5. Deploy. Test login, source registration, monitoring twice, thresholds, score comparison, PDF/CSV and Grok. Check logs if failure. No live workspace testing performed.

## Scope and limits
Direct connectors, team sharing, automated schedules, email delivery, freshness and full DMF catalog execution are not implemented. External sources can be ingested into approved Delta tables outside this app. Existing reports are generated on demand from stored monitoring metadata. Reports/history use up to 1000 records per table and rolling 1/7/30-day periods. Duplicate check uses exact distinct rows and may fail for unsupported complex types or large tables. Null percentage and duplicate percentage thresholds are user-level. Schema drift compares completed runs. Health is the fraction of passed checks; drift alerts are separate. Workbook is included as reference, not executed. UI reconstructed from screenshots, not pixel-identical. No secrets bundled.
