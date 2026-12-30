import json
from uuid import uuid4
from datetime import timedelta
from modules.source_service import ident
from database.repositories import now
from auth.auth_service import require_write

def insert(db,table,values):
    db.execute(f"INSERT INTO {db.table(table)} ({','.join(db.column(table,k) for k in values)}) VALUES ({','.join('?' for _ in values)})",tuple(values.values()))

def run(service,dataset_id,trigger='Manual'):
    require_write()
    repo=service.repo; repo._active(); db=repo.db
    d=repo.get('datasets',dataset_id)
    if not d or d['status']!='Active': raise PermissionError('Active owned dataset required')
    s=repo.get('data_sources',d['source_id'])
    if not s or s['status']!='Active': raise PermissionError('Inactive source')
    names=(d['catalog_name'],d['schema_name'],d['table_name']); schema=service.describe(*names); path='.'.join(map(ident,names))
    if not schema or len(schema)>100: raise ValueError('Supported width: 1–100 columns')
    rid=str(uuid4()); t=db.table
    previous=db.query(f"SELECT run_id FROM {t('monitoring_runs')} WHERE dataset_id=? AND status='Completed' ORDER BY completed_at DESC LIMIT 1",(dataset_id,))
    prev_stats={}; prev_n=None
    if previous:
        for pr in db.query(f"SELECT column_name,statistics_json FROM {t('profiling_results')} WHERE run_id=?",(previous[0]['run_id'],)):
            try: prev_stats[pr['column_name']]=json.loads(pr.get('statistics_json') or '{}')
            except Exception: pass
        prr=db.query(f"SELECT row_count FROM {t('monitoring_runs')} WHERE run_id=?",(previous[0]['run_id'],))
        prev_n=prr[0]['row_count'] if prr else None
    db.execute(f"INSERT INTO {t('monitoring_runs')} (run_id,dataset_id,trigger_type,status,started_at) VALUES (?,?,?,'Running',current_timestamp())",(rid,dataset_id,trigger))
    try:
        expressions=['COUNT(*) AS n', 'COUNT(*)-COUNT(DISTINCT struct(*)) AS duplicates']
        ts_cols=[i for i,c in enumerate(schema) if c['Type'].lower().startswith(('timestamp','date'))]
        num_cols=[i for i,c in enumerate(schema) if c['Type'].lower().startswith(('bigint','double','float','decimal','int','smallint','tinyint'))]
        for i,c in enumerate(schema):
            col=ident(c['Column']); expressions.extend([f'COUNT(*)-COUNT({col}) AS n{i}',f'approx_count_distinct({col}) AS d{i}'])
            if i in ts_cols: expressions.append(f'max({col}) AS mx{i}')
            if i in num_cols: expressions.extend([f'avg({col}) AS av{i}',f'stddev_samp({col}) AS sd{i}'])
        stats=db.query(f"SELECT {','.join(expressions)} FROM {path}")[0]; n=stats['n']; failed=0
        rules=repo.list('quality_rules',1000)
        prefs=json.loads((repo.get('user_settings',repo.user_id) or {}).get('preferences_json') or '{}')
        threshold=float(prefs.get('null_percent_threshold',0))
        dup_threshold=float(prefs.get('duplicate_percent_threshold',0))
        dup=stats['duplicates']; dup_pct=100*dup/n if n else 0
        rule=next((r['rule_id'] for r in rules if r['dataset_id']==dataset_id and r['rule_type']=='duplicate_percent'),None) or repo.create('quality_rules',{'rule_name':'Duplicate rows','rule_type':'duplicate_percent','threshold':dup_threshold,'severity':'High','is_active':True},parent_id=dataset_id)
        failed+=int(dup_pct>dup_threshold)
        db.execute(f"INSERT INTO {t('quality_results')} (result_id,run_id,rule_id,status,observed_value,threshold,failed_rows,checked_at) VALUES (?,?,?,?,?,?,?,current_timestamp())",(str(uuid4()),rid,rule,'FAIL' if dup_pct>dup_threshold else 'PASS',dup_pct,dup_threshold,dup))
        if dup_pct>dup_threshold: alert(db,rid,dataset_id,'Duplicate rows',f'{dup} duplicate rows','High')
        vol_threshold=float(prefs.get('volume_change_threshold',50))
        vol_rule=next((r['rule_id'] for r in rules if r['dataset_id']==dataset_id and r['rule_type']=='volume_change'),None) or repo.create('quality_rules',{'rule_name':'Volume change','rule_type':'volume_change','threshold':vol_threshold,'severity':'High','is_active':True},parent_id=dataset_id)
        if prev_n:
            vol_change=100*abs(n-prev_n)/prev_n if prev_n else 0
            vstatus='FAIL' if vol_change>vol_threshold else 'PASS'; failed+=vstatus=='FAIL'
            db.execute(f"INSERT INTO {t('quality_results')} (result_id,run_id,rule_id,status,observed_value,threshold,failed_rows,checked_at) VALUES (?,?,?,?,?,?,?,current_timestamp())",(str(uuid4()),rid,vol_rule,vstatus,vol_change,vol_threshold,abs(n-prev_n)))
            if vstatus=='FAIL': alert(db,rid,dataset_id,'Volume change',f'Row count changed from {prev_n} to {n} ({vol_change:+.1f}%)','High')
        fresh_total=0
        if ts_cols:
            fi=ts_cols[0]; mx=stats.get(f'mx{fi}'); fresh_total=1
            fresh_threshold=float(prefs.get('freshness_hours_threshold',24))
            frule=next((r['rule_id'] for r in rules if r['dataset_id']==dataset_id and r['rule_type']=='freshness'),None) or repo.create('quality_rules',{'rule_name':'Freshness: '+schema[fi]['Column'],'rule_type':'freshness','column_name':schema[fi]['Column'],'threshold':fresh_threshold,'severity':'Medium','is_active':True},parent_id=dataset_id)
            age=None
            try: age=max(0.0,(now()-mx).total_seconds()/3600) if mx is not None else None
            except Exception: age=None
            fstatus='FAIL' if (age is not None and age>fresh_threshold) else 'PASS'; failed+=fstatus=='FAIL'
            db.execute(f"INSERT INTO {t('quality_results')} (result_id,run_id,rule_id,status,observed_value,threshold,failed_rows,checked_at) VALUES (?,?,?,?,?,?,?,current_timestamp())",(str(uuid4()),rid,frule,fstatus,age,fresh_threshold,0))
            if fstatus=='FAIL': alert(db,rid,dataset_id,'Stale data: '+schema[fi]['Column'],f'Latest value is {age:.1f} hours old (limit {fresh_threshold:.0f}h)','Medium')
        for i,c in enumerate(schema):
            col=c['Column']; nulls=stats[f'n{i}']; distinct=stats[f'd{i}']; pct=100*nulls/n if n else 0; status='FAIL' if pct>threshold else 'PASS'; failed+=status=='FAIL'
            extra={}
            if i in num_cols:
                extra={'avg':stats.get(f'av{i}'),'std':stats.get(f'sd{i}')}
                p=prev_stats.get(col) or {}
                pa,ps,ca,cs=p.get('avg'),p.get('std'),extra['avg'],extra['std']
                if previous and None not in (pa,ps,ca,cs) and ps and abs(ca-pa)/ps>3:
                    z=abs(ca-pa)/ps
                    db.execute(f"INSERT INTO {t('drift_results')} (drift_id,run_id,baseline_run_id,drift_type,column_name,drift_score,severity,details_json,detected_at) VALUES (?,?,?,?,?,?,?,?,current_timestamp())",(str(uuid4()),rid,previous[0]['run_id'],'Distribution',col,round(z,2),'Medium',json.dumps({'metric':'mean','before':pa,'after':ca})))
                    alert(db,rid,dataset_id,'Distribution drift: '+col,f'Mean moved {z:.1f} standard deviations ({pa} → {ca})','Medium')
            db.execute(f"INSERT INTO {t('profiling_results')} (profile_id,run_id,column_name,data_type,row_count,null_count,distinct_count,statistics_json,profiled_at) VALUES (?,?,?,?,?,?,?,?,current_timestamp())",(str(uuid4()),rid,col,c['Type'],n,nulls,distinct,json.dumps({'distinct':'approximate',**extra})))
            rule=repo.create('quality_rules',{'rule_name':'Completeness: '+col,'rule_type':'null_percent','column_name':col,'threshold':threshold,'severity':'Medium','is_active':True},parent_id=dataset_id) if not (existing:=[r for r in rules if r['dataset_id']==dataset_id and r['rule_type']=='null_percent' and r['column_name']==col]) else existing[0]['rule_id']
            db.execute(f"INSERT INTO {t('quality_results')} (result_id,run_id,rule_id,status,observed_value,threshold,failed_rows,checked_at) VALUES (?,?,?,?,?,?,?,current_timestamp())",(str(uuid4()),rid,rule,status,pct,threshold,nulls))
            if status=='FAIL': alert(db,rid,dataset_id,'Missing values: '+col,f'{nulls} null values','Medium')
        if previous:
            old={r['column_name']:r['data_type'] for r in db.query(f"SELECT column_name,data_type FROM {t('profiling_results')} WHERE run_id=?",(previous[0]['run_id'],))}; new={c['Column']:c['Type'] for c in schema}
            for col in sorted(old.keys()|new.keys()):
                if old.get(col)!=new.get(col):
                    db.execute(f"INSERT INTO {t('drift_results')} (drift_id,run_id,baseline_run_id,drift_type,column_name,drift_score,severity,details_json,detected_at) VALUES (?,?,?,?,?,1,'High',?,current_timestamp())",(str(uuid4()),rid,previous[0]['run_id'],'Schema',col,json.dumps({'before':old.get(col),'after':new.get(col)})))
                    alert(db,rid,dataset_id,'Schema change: '+col,'Column added, removed or changed','High')
        total=len(schema)+2+fresh_total; db.execute(f"UPDATE {t('monitoring_runs')} SET status='Completed',completed_at=current_timestamp(),row_count=?,checks_total=?,checks_passed=?,checks_failed=?,health_score=? WHERE run_id=?",(n,total,total-failed,failed,100*(total-failed)/total if n else None,rid)); return rid
    except Exception:
        db.execute(f"UPDATE {t('monitoring_runs')} SET status='Failed',completed_at=current_timestamp(),error_message='Monitoring failed; inspect logs' WHERE run_id=?",(rid,)); raise

def alert(db,rid,did,title,description,severity):
    db.execute(f"INSERT INTO {db.table('alerts')} (alert_id,run_id,dataset_id,severity,title,description,status,detected_at) VALUES (?,?,?,?,?,?,'Open',current_timestamp())",(str(uuid4()),rid,did,severity,title,description))
