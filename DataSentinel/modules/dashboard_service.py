from auth.user_service import register_current_user


def dashboard_data(days=7, source_id=None):
    if days not in (7,30,90): raise ValueError('Invalid period')
    repo=register_current_user(); repo._active(); db=repo.db
    t=db.table
    scope='s.user_id = ?' + (' AND s.source_id = ?' if source_id else '')
    args=(repo.user_id,source_id) if source_id else (repo.user_id,)
    joins=f"FROM {t('datasets')} d JOIN {t('data_sources')} s ON d.source_id=s.source_id"
    runs=f"FROM {t('monitoring_runs')} r JOIN {t('datasets')} d ON r.dataset_id=d.dataset_id JOIN {t('data_sources')} s ON d.source_id=s.source_id"
    period=f' AND r.started_at >= current_timestamp() - INTERVAL {days} DAYS'
    metrics=db.query(f"SELECT COUNT(*) AS runs, AVG(CASE WHEN lower(r.status) IN ('completed','success') THEN r.health_score END) AS health, COALESCE(SUM(r.checks_failed),0) AS failed {runs} WHERE {scope}{period}",args)[0]
    metrics['monitors']=db.query(f"SELECT COUNT(*) AS n FROM {t('monitoring_schedules')} m JOIN {t('datasets')} d ON m.dataset_id=d.dataset_id JOIN {t('data_sources')} s ON d.source_id=s.source_id WHERE {scope} AND m.is_active=true AND d.status='Active' AND s.status='Active'",args)[0]['n']
    alerts=f"FROM {t('alerts')} a JOIN {t('datasets')} d ON a.dataset_id=d.dataset_id JOIN {t('data_sources')} s ON d.source_id=s.source_id WHERE {scope} AND a.detected_at >= current_timestamp() - INTERVAL {days} DAYS"
    metrics['critical']=db.query(f"SELECT COUNT(*) AS n {alerts} AND lower(a.severity)='critical' AND lower(coalesce(a.status,'open')) NOT IN ('resolved','closed')",args)[0]['n']
    palerts=f"FROM {t('alerts')} a JOIN {t('datasets')} d ON a.dataset_id=d.dataset_id JOIN {t('data_sources')} s ON d.source_id=s.source_id WHERE {scope} AND a.detected_at >= current_timestamp() - INTERVAL {2*days} DAYS AND a.detected_at < current_timestamp() - INTERVAL {days} DAYS"
    prev=f' AND r.started_at >= current_timestamp() - INTERVAL {2*days} DAYS AND r.started_at < current_timestamp() - INTERVAL {days} DAYS'
    metrics_prev=db.query(f"SELECT COUNT(*) AS runs, AVG(CASE WHEN lower(r.status) IN ('completed','success') THEN r.health_score END) AS health, COALESCE(SUM(r.checks_failed),0) AS failed {runs} WHERE {scope}{prev}",args)[0]
    metrics_prev['critical']=db.query(f"SELECT COUNT(*) AS n {palerts} AND lower(a.severity)='critical' AND lower(coalesce(a.status,'open')) NOT IN ('resolved','closed')",args)[0]['n']
    failed_daily=db.query(f"SELECT CAST(r.started_at AS DATE) AS day, COALESCE(SUM(r.checks_failed),0) AS failed {runs} WHERE {scope}{period} GROUP BY 1 ORDER BY 1",args)
    alerts_daily=db.query(f"SELECT CAST(a.detected_at AS DATE) AS day, COUNT(*) AS alerts {alerts} GROUP BY 1 ORDER BY 1",args)
    return {'metrics':metrics,'metrics_prev':metrics_prev,'failed_daily':failed_daily,'alerts_daily':alerts_daily,'activity':db.query(f"SELECT CAST(r.started_at AS DATE) AS day, COUNT(*) AS runs {runs} WHERE {scope}{period} GROUP BY 1 ORDER BY 1",args),'alerts':db.query(f"SELECT a.title,a.severity,a.status,a.detected_at {alerts} ORDER BY a.detected_at DESC LIMIT 10",args),'sources':db.query(f"SELECT s.source_name,s.status,COUNT(d.dataset_id) AS datasets FROM {t('data_sources')} s LEFT JOIN {t('datasets')} d ON s.source_id=d.source_id AND d.status='Active' WHERE {scope} GROUP BY s.source_id,s.source_name,s.status ORDER BY s.source_name LIMIT 100",args),'upcoming':db.query(f"SELECT d.table_name,m.next_run_at,m.trigger_type FROM {t('monitoring_schedules')} m JOIN {t('datasets')} d ON m.dataset_id=d.dataset_id JOIN {t('data_sources')} s ON d.source_id=s.source_id WHERE {scope} AND m.is_active=true AND d.status='Active' AND s.status='Active' ORDER BY m.next_run_at LIMIT 10",args),'recommendations':db.query(f"SELECT a.recommendation,a.severity,a.status FROM {t('ai_recommendations')} a JOIN {t('monitoring_runs')} r ON a.run_id=r.run_id JOIN {t('datasets')} d ON r.dataset_id=d.dataset_id JOIN {t('data_sources')} s ON d.source_id=s.source_id WHERE {scope}{period} ORDER BY a.created_at DESC LIMIT 10",args)}
