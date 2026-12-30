import logging
import streamlit as st
import streamlit.components.v1 as components
st.set_page_config(page_title='DataSentinel | DataPattern',page_icon='🛡️',layout='wide')
from auth.auth_service import end_session,login,signup,session_user,ensure_password_column,request_password_reset,reset_password,ROLES
from auth.user_service import register_current_user
import html
from datetime import datetime

from ui.theme import apply_theme,show_company_logo,show_brand_lockup
from ui.dashboard import show_dashboard
from ui.data_sources import show_data_sources
from ui.settings import show_settings
from ui.operations import monitoring,reports,assistant
from notifications.email import smtp_settings,smtp_configured,send_email,save_smtp_settings
from auth.auth_service import current_role

CLOCK_HTML='''<html><body style="margin:0;background:transparent;display:flex;justify-content:center"><div id="tb-clock" style="display:inline-flex;align-items:center;justify-content:center;margin:0 auto;width:fit-content;max-width:100%;background:#fff;border:1px solid #e6ecf3;border-radius:999px;padding:5px 14px;color:#5b6b7c;font-weight:600;font-size:11.5px;white-space:nowrap;font-family:'Segoe UI',Arial,sans-serif;box-shadow:0 2px 10px rgba(13,38,61,.05)"></div><script>
const el=document.getElementById('tb-clock');
function tbTick(){const n=new Date();const d=n.toLocaleDateString(undefined,{day:'2-digit',month:'short',year:'numeric'});const t=n.toLocaleTimeString(undefined,{hour:'numeric',minute:'2-digit',hour12:true});el.textContent=d+' \u2022 '+t;}
tbTick();setInterval(tbTick,1000);
</script></body></html>'''

def start_session(user):
    st.session_state['session_user']={'user_id':user['user_id'],'email':user['email'],'name':user['display_name'] or user['email'],'role':user['role']}
    st.session_state['session_active']=True; st.session_state['current_page']='Dashboard'; st.rerun()

def auth_page():
    _,card,_=st.columns([1,1.6,1])
    with card:
        st.markdown('<div class="brand-lockup"><div class="brand-name-center">DataSentinel</div><div class="brand-sub-center">Data Monitoring &amp; Observability Platform</div></div>',unsafe_allow_html=True)
        if st.session_state.get('auth_view')=='otp':
            femail=st.session_state.get('fp_email','')
            st.markdown('<div class="auth-head"><h2>Verify OTP</h2></div>',unsafe_allow_html=True)
            st.markdown(f'<p class="otp-note">Enter the 6-digit code sent to <b>{html.escape(femail)}</b>.</p>',unsafe_allow_html=True)
            with st.form('ds_otp'):
                otp=st.text_input('OTP',placeholder='6-digit code',icon=':material/verified:',label_visibility='collapsed')
                pw=st.text_input('New password',type='password',placeholder='New password (minimum 8 characters)',icon=':material/lock:',label_visibility='collapsed')
                pw2=st.text_input('Confirm new password',type='password',placeholder='Confirm new password',icon=':material/lock:',label_visibility='collapsed')
                if st.form_submit_button('Update Password',type='primary',use_container_width=True):
                    if pw!=pw2: st.error('Passwords do not match.')
                    else:
                        ok,err=reset_password(femail,otp,pw)
                        if err: st.error(err)
                        else:
                            st.session_state.pop('fp_email',None); st.session_state['auth_view']='login'; st.session_state['flash']='OTP verified. Password updated — login with your new password.'; st.rerun()
            if st.button('Back to Login',key='otp_back',type='secondary',use_container_width=True): st.session_state['auth_view']='login'; st.rerun()
            return
        if st.session_state.get('auth_view')=='forgot':
            st.markdown('<div class="auth-head"><h2>Forgot Password</h2></div>',unsafe_allow_html=True)
            with st.form('ds_forgot'):
                femail=st.text_input('Email',placeholder='Account email',icon=':material/mail:',label_visibility='collapsed')
                if st.form_submit_button('Send OTP',type='primary',use_container_width=True):
                    _,err=request_password_reset(femail)
                    if err: st.error(err)
                    else:
                        st.session_state['fp_email']=(femail or '').strip().lower(); st.session_state['auth_view']='otp'; st.rerun()
            if st.button('Back to Login',key='forgot_back',type='secondary',use_container_width=True): st.session_state['auth_view']='login'; st.rerun()
            return
        if st.session_state.get('auth_view')=='signup':
            st.markdown('<div class="auth-head"><h2>Create Your Account</h2></div>',unsafe_allow_html=True)
            with st.form('ds_signup'):
                name=st.text_input('Full name',placeholder='Full Name',icon=':material/person:',label_visibility='collapsed')
                email2=st.text_input('Email',placeholder='Email address',icon=':material/mail:',label_visibility='collapsed')
                pw2=st.text_input('Password (minimum 8 characters)',type='password',placeholder='Password',icon=':material/lock:',label_visibility='collapsed')
                role=st.selectbox('Role',ROLES,label_visibility='collapsed')
                if st.form_submit_button('Sign Up',type='primary',use_container_width=True):
                    user,err=signup(name,email2,pw2,role)
                    if err: st.error(err)
                    else: start_session(user)
            st.markdown('<p class="auth-foot">Already have an account?</p>',unsafe_allow_html=True)
            if st.button('Login',key='to_login',type='secondary',use_container_width=True): st.session_state['auth_view']='login'; st.rerun()
        else:
            flash=st.session_state.pop('flash',None)
            if flash: st.success(flash)
            st.markdown('<div class="auth-head"><h2>Welcome Back</h2></div>',unsafe_allow_html=True)
            with st.form('ds_login'):
                email=st.text_input('Email',placeholder='User Name / Email',icon=':material/person:',label_visibility='collapsed')
                pw=st.text_input('Password',type='password',placeholder='Password',icon=':material/lock:',label_visibility='collapsed')
                if st.form_submit_button('Login',type='primary',use_container_width=True):
                    user,err=login(email,pw)
                    if err: st.error(err)
                    else: start_session(user)
            st.markdown('<p class="auth-foot">New to DataSentinel?</p>',unsafe_allow_html=True)
            if st.button('Sign Up',key='to_signup',type='secondary',use_container_width=True): st.session_state['auth_view']='signup'; st.rerun()

@st.dialog('🔔 Notifications', width='large')
def notif_dialog():
    try:
        repo=register_current_user(); repo._active()
    except Exception:
        st.error('Login required.'); return
    try:
        open_ct=sum(1 for x in repo.list('alerts',1000) if (x.get('status') or '')=='Open')
        st.caption(f'{open_ct} open alert(s) across your datasets. Alert emails are sent to your active recipients after each scheduled monitoring run.')
    except Exception:
        pass
    cfg=smtp_settings(repo)
    if cfg['source']=='environment':
        st.info('SMTP is configured via app environment variables — they take precedence over the form below.')
    elif cfg['source']=='app':
        st.success('SMTP is configured from the saved notification settings below.')
    else:
        st.warning('Email notifications are not configured yet. Save your email details below to enable report and alert emails.')
    if current_role()=='Viewer':
        st.info('Viewer role is read-only. Ask an Admin or Data Engineer to configure notifications.'); return
    with st.form('tb_notif_form'):
        provider=st.selectbox('Email provider',['Gmail','Outlook / Hotmail','Yahoo Mail','Other (advanced)'],help='Pick your email service — SMTP host & port are filled automatically.')
        if provider=='Other (advanced)':
            host=st.text_input('SMTP host',value=cfg.get('host') or '',placeholder='smtp.example.com')
            port=st.number_input('SMTP port',min_value=1,max_value=65535,value=int(cfg.get('port') or 587))
            suser=st.text_input('SMTP user',value=cfg.get('user') or '')
            spass=st.text_input('SMTP password',type='password',value='',placeholder='Leave blank to keep the saved password' if cfg.get('password') else 'Account or app password')
            sender=st.text_input('From address',value=cfg.get('sender') or '')
        else:
            host={'Gmail':'smtp.gmail.com','Outlook / Hotmail':'smtp.office365.com','Yahoo Mail':'smtp.mail.yahoo.com'}[provider]
            port=587; sender=''
            suser=st.text_input('Your email address',value=cfg.get('user') or '',placeholder={'Gmail':'you@gmail.com','Outlook / Hotmail':'you@outlook.com','Yahoo Mail':'you@yahoo.com'}[provider])
            spass=st.text_input('App password',type='password',value='',placeholder='16-character Gmail App Password' if provider=='Gmail' else 'Your email account password')
            if provider=='Gmail':
                st.caption('Gmail needs an App Password — Google Account → Security → 2-Step Verification → App Passwords.')
        if st.form_submit_button('Save notification settings',type='primary'):
            try:
                save_smtp_settings(repo,host,port,suser,spass,sender)
                st.success('Notification settings saved.')
            except Exception as e:
                st.error(f'Could not save: {e}')
    if smtp_configured(repo):
        to=st.text_input('Send test email to',value=cfg.get('user') or cfg.get('sender') or '')
        if st.button('Send test email'):
            ok,err=send_email(smtp_settings(repo),to,'DataSentinel test notification','<div style="font-family:Arial,sans-serif;color:#0d263d"><h3>DataSentinel</h3><p>Your notification settings work. Report and alert emails will arrive from this address.</p></div>')
            if ok: st.success('Test email sent to '+str(to))
            else: st.error('Send failed: '+str(err))


def main():
    apply_theme()
    if not st.session_state.get('_pw_col_ready'): ensure_password_column(); st.session_state['_pw_col_ready']=True
    user=session_user()
    if not user:
        auth_page(); return
    try:
        repo=register_current_user(); pages={'Dashboard':show_dashboard,'Data Sources':show_data_sources,'Monitoring':monitoring,'Reports':reports,'AI Recommendations':assistant,'Settings':show_settings}
        with st.sidebar:
            show_company_logo(); st.markdown('<div class="nav-label">NAVIGATION</div>',unsafe_allow_html=True)
            for page in pages:
                if st.button(page,key='nav_'+page,use_container_width=True,type='primary' if st.session_state.get('current_page','Dashboard')==page else 'secondary'): st.session_state['current_page']=page; st.rerun()
        display=html.escape(user['name']); st.session_state['display_name']=display; initial=display[0].upper()
        clock_txt=datetime.now().strftime('%a, %d %b %Y \u2022 %I:%M:%S %p')
        bar,btn,bell=st.columns([7.4,1.15,0.6],vertical_alignment='center')
        bar.markdown(f'<div class="topbar-v2"><div class="tb-brand"><div class="tb-name">DataSentinel</div><div class="tb-slogan">Data Monitoring &amp; Observability Platform</div></div><div class="tb-clock-txt">{clock_txt}</div><div class="tb-user"><span class="tb-avatar">{initial}</span><span class="tb-username">{display}</span></div></div>',unsafe_allow_html=True)
        btn.button('Sign Out',key='tb_signout',type='secondary',use_container_width=True,on_click=end_session)
        bell.button('🔔',key='tb_bell',use_container_width=True,on_click=lambda: st.session_state.update(show_notif=True))
        if st.session_state.pop('show_notif',False): notif_dialog()
        pages.get(st.session_state.get('current_page'),show_dashboard)()
    except Exception:
        logging.exception('Application error'); st.error('Operation failed. Check application logs.')
if __name__=='__main__': main()
