import html
import streamlit as st
import pandas as pd
from datetime import datetime, timedelta, timezone
from modules.source_service import SourceService
from auth.auth_service import current_role
from monitoring.engine import run
from reports.pdf_report import pdf
from ai.grok import ask
from monitoring.engine import insert
from uuid import uuid4


def _badge(severity):
    slug = {'critical': 'critical', 'high': 'high', 'medium': 'medium'}.get((severity or '').strip().lower(), 'info')
    label = (severity or 'Info').strip().title() or 'Info'
    return f'<span class="sev-badge sev-{slug}">{html.escape(label)}</span>'


def _email_report(repo, period, pdf_bytes, summary, recipients, latest_run_id):
    from notifications.email import send_email, smtp_settings
    from datetime import datetime, timezone
    from monitoring.engine import insert
    now_ts = datetime.now(timezone.utc).replace(tzinfo=None)
    report_id = str(uuid4())
    insert(repo.db, 'reports', {'report_id': report_id, 'run_id': latest_run_id, 'user_id': repo.user_id,
        'report_name': f'DataSentinel {period} report', 'file_path': f'DataSentinel_{period}.pdf',
        'format': 'PDF', 'status': 'Sent', 'created_at': now_ts})
    body = (f'<div style="font-family:Arial,sans-serif;color:#0d263d"><h2 style="color:#033c67">DataSentinel {period} report</h2>'
            f'<p>Monitoring runs: {summary["runs"]}<br>Checks: {summary["checks"]}<br>Failed checks: {summary["failed"]}</p>'
            '<p>The full PDF report is attached.</p></div>')
    ok = 0
    cfg = smtp_settings(repo)
    for r in recipients:
        sent, err = send_email(cfg, r['email'], f'DataSentinel {period} report', body,
                               attachment=pdf_bytes, attachment_name=f'DataSentinel_{period}.pdf')
        insert(repo.db, 'notification_logs', {'notification_id': str(uuid4()), 'report_id': report_id,
            'recipient_id': r['recipient_id'], 'recipient_email': r['email'],
            'status': 'Sent' if sent else 'Failed', 'error_message': err,
            'attempted_at': now_ts, 'sent_at': now_ts if sent else None})
        if sent: ok += 1
    if ok == len(recipients): st.success(f'Report emailed to {ok} recipient(s).')
    elif ok: st.warning(f'Report emailed to {ok} of {len(recipients)} recipient(s). Check logs for failures.')
    else: st.error('Email delivery failed for all recipients. Check SMTP configuration and logs.')


def _next_run(cron):
    base=datetime.now(timezone.utc).replace(tzinfo=None)
    if cron:
        parts=cron.split()
        try:
            m,h=int(parts[1]),int(parts[2])
            nxt=base.replace(hour=h,minute=m,second=0,microsecond=0)
            return nxt+timedelta(days=1) if nxt<=base else nxt
        except Exception: pass
    return base+timedelta(days=1)

IST=timezone(timedelta(hours=5,minutes=30))

def _cron_ist(cron):
    """Show a UTC quartz cron's hour:minute in IST for display."""
    try:
        p=(cron or '').split()
        h,m=int(p[2]),int(p[1])
        return datetime(2000,1,1,h,m,tzinfo=timezone.utc).astimezone(IST).strftime('%H:%M IST')
    except Exception: return cron or ''


def monitoring():
    st.title('Monitoring'); service=SourceService(); datasets={d['dataset_id']:d['table_name'] for d in service.datasets() if d['status']=='Active'}
    flash=st.session_state.pop('flash_sched',None)
    if flash: st.success(flash)
    can_write=current_role()!='Viewer'
    if datasets:
        did=st.selectbox('Dataset',list(datasets),format_func=datasets.get)
        if can_write:
            if st.button('Run monitoring',type='primary'):
                with st.spinner('Checking dataset...'): rid=run(service,did)
                st.success('Monitoring completed: '+rid)
        else: st.info('Viewer role: monitoring results are read-only. Ask an Admin or Data Engineer to run checks.')
        rows=[r for r in service.repo.list('monitoring_runs',1000) if r['dataset_id']==did]; rows.sort(key=lambda r:str(r['started_at']))
        completed=[r for r in rows if r['status']=='Completed']; scores=[r for r in completed if r['health_score'] is not None]
        if scores:
            st.metric('Latest health score',f"{scores[-1]['health_score']:.1f}%",f"{scores[-1]['health_score']-scores[-2]['health_score']:+.1f} pp" if len(scores)>1 else None)
            st.line_chart(pd.DataFrame(scores),x='started_at',y='health_score')
        st.dataframe(rows,hide_index=True)
        ids={r['run_id'] for r in rows}
        for title,table in [('Detected issues','alerts'),('Column profiles','profiling_results'),('Drift','drift_results'),('Quality checks','quality_results')]:
            rows_t=[r for r in service.repo.list(table,1000) if r['run_id'] in ids]
            with st.expander(title):
                if table=='alerts' and rows_t:
                    rows_t.sort(key=lambda r:str(r.get('detected_at')))
                    for a in rows_t[:25]:
                        st.markdown(_badge(a.get('severity'))+' <b>'+html.escape(str(a.get('title') or ''))+'</b> — '+html.escape(str(a.get('description') or '')),unsafe_allow_html=True)
                    if len(rows_t)>25: st.caption(f'Showing 25 of {len(rows_t)} issues.')
                st.dataframe(rows_t,hide_index=True)
        with st.expander('Automated monitoring schedules'):
            st.caption('The DataSentinel Automated Monitoring job (every 15 minutes) runs each schedule that is due and emails new alerts when SMTP is configured. All times are shown in IST (India Standard Time).')
            scheds=[s for s in service.repo.list('monitoring_schedules',1000) if s['dataset_id']==did and s['is_active']]
            if scheds:
                for s in scheds:
                    c1,c2=st.columns([5,1])
                    if s['trigger_type']=='Data arrival':
                        label='When new data arrives (checked every 15 min)'
                    else:
                        label=f"{s['trigger_type']} at {_cron_ist(s.get('cron_expression'))}"
                    nxt=s.get('next_run_at')
                    try: nxt_txt=pd.Timestamp(nxt).tz_localize('UTC').tz_convert('Asia/Kolkata').strftime('%d %b %Y, %H:%M IST') if nxt is not None else '—'
                    except Exception: nxt_txt=str(nxt or '—')
                    c1.markdown(f"**{label}** · next run: {nxt_txt}")
                    if can_write and c2.button('Remove',key='rm_'+s['schedule_id']):
                        service.repo.update('monitoring_schedules',s['schedule_id'],{'is_active':False}); st.rerun()
            else: st.caption('No active schedules for this dataset.')
            if can_write:
                with st.form('ds_sched_form'):
                    st.write('New schedule (IST)')
                    ttype=st.selectbox('Trigger type',['Daily at IST time','When new data arrives'],help='Daily runs monitoring once a day at your chosen India time. When new data arrives monitors automatically whenever new rows appear in the dataset (checked every 15 minutes), and results show here plus alert emails.')
                    cron=''
                    if ttype=='Daily at IST time':
                        rt=st.time_input('Run daily at (IST)')
                        uh=rt.hour-5; um=rt.minute-30
                        if um<0: um+=60; uh-=1
                        cron=f'0 {um%60} {uh%24} * * ?'
                    if st.form_submit_button('Create schedule',type='primary'):
                        try:
                            if ttype=='When new data arrives':
                                nxt=datetime.now(timezone.utc).replace(tzinfo=None); stored='Data arrival'
                            else:
                                nxt=_next_run(cron); stored='Daily'
                            service.repo.create('monitoring_schedules',{'trigger_type':stored,'cron_expression':cron,'timezone':'Asia/Kolkata','is_active':True,'next_run_at':nxt},parent_id=did)
                            st.session_state['flash_sched']='Schedule created. The monitoring job picks it up on its next run (within 15 minutes).'
                            st.rerun()
                        except Exception as e: st.error(f'Could not create schedule: {e}')
    else: st.info('Register a dataset first.')
    with st.expander('Pipeline run monitoring (Databricks Jobs)'):
        st.caption('Only administrator-approved job IDs are accessible.')
        import os
        jobs=[x.strip() for x in os.getenv('DATASENTINEL_JOB_IDS','').split(',') if x.strip().isdigit()]
        if jobs:
            job=st.selectbox('Job ID',jobs)
            if st.button('Load job runs'):
                from databricks.sdk import WorkspaceClient
                st.dataframe([{'run_id':r.run_id,'name':r.run_name,'state':str(r.state.life_cycle_state) if r.state else '', 'result':str(r.state.result_state) if r.state else ''} for r in WorkspaceClient().jobs.list_runs(job_id=int(job),limit=25)],hide_index=True)
        else: st.info('Configure DATASENTINEL_JOB_IDS and grant job view permission.')

def reports():
    st.title('Reports'); repo=SourceService().repo
    period=st.selectbox('Report period',['Daily','Weekly','Monthly']); days={'Daily':1,'Weekly':7,'Monthly':30}[period]
    cutoff=datetime.now(timezone.utc).replace(tzinfo=None)-timedelta(days=days)
    runs=[r for r in repo.list('monitoring_runs',1000) if r['status']=='Completed' and r['started_at'] and r['started_at'].replace(tzinfo=None)>=cutoff]
    if not runs: st.info('No completed runs in this rolling period.'); return
    ids={r['run_id'] for r in runs}; profiles=[r for r in repo.list('profiling_results',1000) if r['run_id'] in ids]
    st.dataframe(runs,hide_index=True)
    summary={'period':period,'runs':len(runs),'checks':sum(r['checks_total'] or 0 for r in runs),'failed':sum(r['checks_failed'] or 0 for r in runs)}
    alerts_period=[a for a in repo.list('alerts',1000) if a['run_id'] in ids]
    if alerts_period:
        st.subheader('Severity summary')
        counts={}
        for a in alerts_period:
            counts[(a.get('severity') or 'Info').strip().title() or 'Info']=counts.get((a.get('severity') or 'Info').strip().title() or 'Info',0)+1
        st.markdown(' '.join(_badge(s)+f' <b>{n}</b>' for s,n in sorted(counts.items())),unsafe_allow_html=True)
    pdf_bytes=pdf(summary,profiles)
    st.download_button('Download PDF',pdf_bytes,file_name=f'DataSentinel_{period}.pdf',mime='application/pdf')
    st.download_button('Download monitoring CSV',pd.DataFrame(runs).to_csv(index=False),file_name=f'DataSentinel_{period}.csv')
    st.subheader('Email delivery')
    from notifications.email import smtp_configured
    from modules.settings_service import SettingsService
    recipients=[r for r in SettingsService(repo).recipients() if r['is_active']]
    if not smtp_configured(repo):
        st.info('Email delivery is not configured. Click the 🔔 bell in the top bar to save SMTP settings in the app, or ask an administrator to set the SMTP_* environment variables.')
    elif not recipients:
        st.info('No active report recipients. Add recipients in Settings to enable email delivery.')
    else:
        names=', '.join(r['email'] for r in recipients)
        confirm=st.checkbox(f'Send this {period} PDF report to {len(recipients)} recipient(s): {names}')
        if st.button('Email report',type='primary',disabled=not confirm):
            with st.spinner('Sending report emails...'):
                latest=max(runs,key=lambda r:str(r.get('started_at')))
                _email_report(repo,period,pdf_bytes,summary,recipients,latest['run_id'])

def assistant():
    st.title('AI Recommendations'); repo=SourceService().repo; datasets={d['dataset_id']:d['table_name'] for d in repo.list('datasets',1000)}
    if not datasets: st.info('Register a dataset first.'); return
    did=st.selectbox('Dataset',list(datasets),format_func=datasets.get)
    runs=[r for r in repo.list('monitoring_runs',1000) if r['dataset_id']==did]; ids={r['run_id'] for r in runs}
    alerts=[a for a in repo.list('alerts',1000) if a['run_id'] in ids]
    for a in alerts[:10]: st.warning(a['title']+' — '+a['description'])
    st.caption('Grok receives selected dataset monitoring metadata, not raw records. External API charges may apply.')
    consent=st.checkbox('I am authorized to send this monitoring metadata to xAI')
    q=st.text_area('Ask about data quality or request corrective recommendations',max_chars=2000)
    if st.button('Ask Grok',disabled=not consent or not q.strip()):
        try:
            context={'runs':runs[-10:],'alerts':alerts[:20],'profiles':[p for p in repo.list('profiling_results',1000) if p['run_id'] in ids][:40]}
            answer=ask(q,context); st.write(answer)
            cid=str(uuid4())
            for role,content in [('user',q),('assistant',answer)]: insert(repo.db,'chat_history',{'message_id':str(uuid4()),'conversation_id':cid,'user_id':repo.user_id,'dataset_id':did,'message_role':role,'content':content,'created_at':datetime.now(timezone.utc).replace(tzinfo=None)})
        except Exception as e: st.error('Grok request or history save failed. Check API configuration, credits and logs.')
    with st.expander('Chat history'):
        for m in sorted([m for m in repo.list('chat_history',1000) if m['dataset_id']==did],key=lambda m:str(m['created_at'])): st.write(m['message_role']+': '+m['content'])
