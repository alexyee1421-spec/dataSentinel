import logging
from zoneinfo import available_timezones
import streamlit as st
from auth.user_service import register_current_user
from modules.settings_service import SettingsService


def show_settings():
    st.title('Settings')
    st.caption('Manage your account and persistent preferences.')
    repo = register_current_user()
    service = SettingsService(repo)
    profile = repo.get('users',repo.user_id)
    saved = service.load()
    st.subheader('Authenticated profile')
    st.write(profile.get('display_name') or profile['email'])
    st.write(profile['email'])
    prefix = 'ds43_' + repo.user_id + '_'
    zones = sorted(available_timezones() | {saved['timezone'], 'Asia/Kolkata', 'UTC'})
    with st.form(prefix+'preferences'):
        zone = st.selectbox('Time zone', zones, index=zones.index(saved['timezone']),key=prefix+'zone')
        email = st.checkbox('Monitoring report emails',value=saved['email_notifications'],key=prefix+'email')
        critical = st.checkbox('Critical issue notifications',value=saved['critical_alerts'],key=prefix+'critical')
        st.caption('Report format: PDF. Delivery and scheduling will be enabled in later phases.')
        if st.form_submit_button('Save Settings',type='primary'):
            try:
                service.save(zone,email,critical)
                st.success('Settings saved to Databricks.')
            except Exception:
                logging.exception('Settings save failed')
                st.error('Save or audit logging failed. Reload to check stored values.')
    st.subheader('Additional report recipients')
    st.caption('Only add authorized recipients. Email delivery is not yet enabled.')
    with st.form(prefix+'recipient',clear_on_submit=True):
        address=st.text_input('Email address')
        if st.form_submit_button('Add recipient'):
            try:
                service.add_recipient(address)
                st.success('Recipient saved.')
            except ValueError:
                st.error('Enter a valid email address.')
            except Exception:
                logging.exception('Recipient save failed')
                st.error('Recipient save or audit logging failed.')
    for row in service.recipients():
        if row['is_active']:
            a,b=st.columns([4,1])
            a.text(row['email'])
            if b.button('Remove',key=prefix+row['recipient_id']):
                service.remove_recipient(row['recipient_id'])
                st.rerun()

    st.subheader('Quality thresholds')
    import json
    row=repo.get('user_settings',repo.user_id) or {}
    prefs=json.loads(row.get('preferences_json') or '{}')
    with st.form('quality_thresholds'):
        null=st.number_input('Maximum null percentage',0.0,100.0,float(prefs.get('null_percent_threshold',0)))
        dup=st.number_input('Maximum duplicate percentage',0.0,100.0,float(prefs.get('duplicate_percent_threshold',0)))
        if st.form_submit_button('Save thresholds'):
            prefs.update(null_percent_threshold=null,duplicate_percent_threshold=dup)
            repo.save_settings({'timezone':row.get('timezone') or 'Asia/Kolkata','email_notifications':bool(row.get('email_notifications')),'preferences_json':json.dumps(prefs)})
            st.success('Thresholds saved')
    st.subheader('Team access')
    from auth.auth_service import current_role
    if current_role()=='Admin':
        from database.database_service import DatabaseService
        db=DatabaseService()
        try:
            users=db.query(f"SELECT user_id,email,display_name,role,is_active FROM {DatabaseService.table('users')} ORDER BY email")
            st.caption('Role changes apply at the member\'s next login. Your own account is managed via signup/OTP reset.')
            for u in users:
                if u['user_id']==repo.user_id:
                    st.write(f"**{u['display_name'] or u['email']}** — {u['email']} · you ({u['role']})")
                    continue
                c1,c2,c3,c4=st.columns([4,2,1.4,1])
                c1.markdown(f"**{u['display_name'] or u['email']}** — {u['email']}")
                roles=['Viewer','Data Engineer','Admin']
                new_role=c2.selectbox('Role',roles,index=roles.index(u['role']) if u['role'] in roles else 0,key='role_'+u['user_id'],label_visibility='collapsed')
                active=c3.checkbox('Active',value=bool(u['is_active']),key='act_'+u['user_id'])
                if c4.button('Save',key='sv_'+u['user_id']):
                    db.execute(f"UPDATE {DatabaseService.table('users')} SET role=?,is_active=? WHERE user_id=?",(new_role,bool(active),u['user_id']))
                    service.audit('UPDATE','users',u['user_id'])
                    st.success(f"Updated {u['email']}.")
        except Exception:
            logging.exception('Team management failed')
            st.error('Could not load team members. Check app permissions and logs.')
    else:
        st.info('Owner-only application access is enforced. Ask an Administrator to manage team members and roles.')

    st.subheader('Email delivery (SMTP)')
    from notifications.email import smtp_configured, smtp_settings
    cfg = smtp_settings(repo)
    if smtp_configured(repo):
        src = 'app environment variables' if cfg['source']=='environment' else 'the 🔔 notification settings saved in this app'
        st.success(f'SMTP email delivery is configured from {src}. Reports can be emailed to your active recipients from the Reports page.')
    else:
        st.info('Email delivery is not configured. Click the 🔔 bell in the top bar to save SMTP settings in the app, or set the SMTP_* environment variables.')

    st.subheader('Audit log')
    logs = repo.list('audit_logs', 50)
    if logs:
        logs = sorted(logs, key=lambda r: str(r.get('created_at')), reverse=True)
        st.dataframe([{k: r[k] for k in ('action', 'resource_type', 'resource_id', 'status', 'created_at')} for r in logs], hide_index=True)
    else:
        st.caption('No audit activity recorded yet. Actions like settings changes and recipient updates are logged here.')
