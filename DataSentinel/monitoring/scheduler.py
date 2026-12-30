"""DataSentinel scheduled monitoring worker.

Runs inside the 'DataSentinel Automated Monitoring' Lakeflow Job, outside any
app session, using the job run-as identity's Databricks credentials:
1. finds every active monitoring schedule that is due,
2. runs the monitoring engine as the schedule owner (owner-scoped repositories),
3. advances next_run_at,
4. emails new alerts to the owner's active recipients when SMTP is configured.
"""
import json
import logging
from datetime import timedelta
from uuid import uuid4

from database.database_service import DatabaseService
from database.repositories import Repositories, now
from modules.source_service import SourceService
from monitoring.engine import run, insert


class WorkerSourceService:
    """Session-free SourceService: reuses schema discovery; no session checks."""

    def __init__(self, repo):
        self.repo = repo
        self.db = repo.db

    allowed_schemas = SourceService.allowed_schemas
    tables = SourceService.tables
    describe = SourceService.describe


ARRIVAL_POLL_INTERVAL = timedelta(minutes=15)

def _advance(db, schedule, started):
    """Move next_run_at forward after a run (arrival poll, daily, or cron h:m)."""
    if schedule.get('trigger_type') == 'Data arrival':
        nxt = started + ARRIVAL_POLL_INTERVAL
    else:
        cron = schedule.get('cron_expression') or ''
        nxt = started + timedelta(days=1)
        parts = cron.split()
        if schedule.get('trigger_type') == 'Custom cron' and len(parts) >= 3:
            try:
                m, h = int(parts[1]), int(parts[2])
                cand = started.replace(hour=h, minute=m, second=0, microsecond=0)
                nxt = cand + timedelta(days=1) if cand <= started else cand
            except Exception:
                pass
    db.execute(f"UPDATE {db.table('monitoring_schedules')} SET next_run_at=? "
               "WHERE schedule_id=? AND is_active=true", (nxt, schedule['schedule_id']))

def _row_watermark(db, dataset_id):
    """Current row count of the dataset's table as a string; None if unreadable."""
    try:
        rows = db.query(f"SELECT catalog_name, schema_name, table_name FROM {db.table('datasets')} "
                        "WHERE dataset_id=? AND status='Active'", (dataset_id,))
        if not rows:
            return None
        d = rows[0]
        cnt = db.query("SELECT COUNT(*) AS c FROM "
                       f"`{d['catalog_name']}`.`{d['schema_name']}`.`{d['table_name']}`")
        return str(cnt[0]['c'])
    except Exception:
        logging.exception('Watermark check failed for dataset %s', dataset_id)
        return None


def _notify(repo, db, run_id):
    """Email new alerts from this run to the owner's active recipients."""
    from notifications.email import smtp_configured, smtp_settings, send_email
    try:
        settings = repo.get('user_settings', repo.user_id) or {}
        prefs = json.loads(settings.get('preferences_json') or '{}')
        recipients = db.query(f"SELECT recipient_id,email FROM {db.table('email_recipients')} "
                              "WHERE user_id=? AND is_active=true", (repo.user_id,))
        alerts = db.query(f"SELECT severity,title,description FROM {db.table('alerts')} "
                          "WHERE run_id=? AND status='Open'", (run_id,))
        if not alerts or not recipients or not smtp_configured(repo):
            return
        cfg = smtp_settings(repo)
        want_all = bool(settings.get('email_notifications'))
        want_critical = bool(prefs.get('critical_alerts', True))
        sending = [a for a in alerts
                   if want_all or (want_critical and (a.get('severity') or '').lower() == 'critical')]
        if not sending:
            return
        rows = ''.join(f"<p><b>{a['severity']}</b> — {a['title']}: {a['description']}</p>" for a in sending)
        body = (f'<div style="font-family:Arial,sans-serif;color:#0d263d">'
                f'<h2 style="color:#033c67">DataSentinel alerts</h2>{rows}</div>')
        for r in recipients:
            sent, err = send_email(cfg, r['email'], 'DataSentinel monitoring alerts', body)
            insert(db, 'notification_logs', {'notification_id': str(uuid4()), 'report_id': None,
                'recipient_id': r['recipient_id'], 'recipient_email': r['email'],
                'status': 'Sent' if sent else 'Failed', 'error_message': err,
                'attempted_at': now(), 'sent_at': now() if sent else None})
    except Exception:
        logging.exception('Alert notification failed for run %s', run_id)


def run_due(limit=25):
    """Run every due schedule once. Returns a list of per-schedule results."""
    db = DatabaseService()
    due = db.query(f"SELECT schedule_id,dataset_id,trigger_type,cron_expression,watermark_value "
                   f"FROM {db.table('monitoring_schedules')} WHERE is_active=true "
                   "AND (next_run_at IS NULL OR next_run_at<=current_timestamp()) LIMIT ?", (limit,))
    results = []
    for s in due:
        owner = db.query(
            f"SELECT u.user_id FROM {db.table('datasets')} d "
            f"JOIN {db.table('data_sources')} src ON d.source_id=src.source_id "
            f"JOIN {db.table('users')} u ON src.user_id=u.user_id "
            "WHERE d.dataset_id=? AND d.status='Active' AND src.status='Active' AND u.is_active=true",
            (s['dataset_id'],))
        if not owner:
            db.execute(f"UPDATE {db.table('monitoring_schedules')} SET is_active=false WHERE schedule_id=?",
                       (s['schedule_id'],))
            results.append({'schedule_id': s['schedule_id'], 'status': 'skipped: no active owner/dataset'})
            continue
        repo = Repositories(owner[0]['user_id'], db=db)
        service = WorkerSourceService(repo)
        started = now()
        if s.get('trigger_type') == 'Data arrival':
            wm = _row_watermark(db, s['dataset_id'])
            last = s.get('watermark_value')
            _advance(db, s, started)
            if wm is None:
                results.append({'schedule_id': s['schedule_id'], 'status': 'skipped: dataset table not readable'})
                continue
            if wm == last:
                results.append({'schedule_id': s['schedule_id'], 'status': 'no new data'})
                continue
            try:
                rid = run(service, s['dataset_id'], trigger='Scheduled')
                db.execute(f"UPDATE {db.table('monitoring_schedules')} SET watermark_value=? "
                           "WHERE schedule_id=?", (wm, s['schedule_id']))
                _notify(repo, db, rid)
                results.append({'schedule_id': s['schedule_id'], 'run_id': rid, 'status': 'completed: new data detected'})
            except Exception as exc:
                logging.exception('Arrival-triggered run failed for dataset %s', s['dataset_id'])
                results.append({'schedule_id': s['schedule_id'], 'status': f'failed: {exc}'})
            continue
        try:
            rid = run(service, s['dataset_id'], trigger='Scheduled')
            _advance(db, s, started)
            _notify(repo, db, rid)
            results.append({'schedule_id': s['schedule_id'], 'run_id': rid, 'status': 'completed'})
        except Exception as exc:
            logging.exception('Scheduled run failed for dataset %s', s['dataset_id'])
            _advance(db, s, started)
            results.append({'schedule_id': s['schedule_id'], 'status': f'failed: {exc}'})
    return results
