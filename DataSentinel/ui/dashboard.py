import html
from datetime import datetime, timedelta

import streamlit as st
from ui.theme import greeting
from modules.source_service import SourceService
from modules.dashboard_service import dashboard_data

MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
SEV_COLORS = {'critical': '#c0392b', 'high': '#e67e22', 'medium': '#c9a227'}


def go(page):
    st.session_state['current_page'] = page


def esc(v):
    return html.escape(str(v if v not in (None, '') else '—'))


def donut(pct, color):
    try:
        pct = max(0.0, min(100.0, float(pct or 0)))
    except Exception:
        pct = 0.0
    return f'<div class="donut" style="background:conic-gradient({color} {pct * 3.6:.1f}deg,#eef2f7 0deg)"><b>{pct:.0f}%</b></div>'


def delta(cur, prev, invert=False):
    """% change badge vs previous period; invert=True when lower is better."""
    try:
        cur = float(cur or 0)
        prev = float(prev or 0)
    except Exception:
        return ''
    if prev <= 0:
        return '<span class="delta flat">—</span>'
    ch = (cur - prev) / prev * 100
    good = ch <= 0 if invert else ch >= 0
    return f'<span class="delta {"up" if good else "down"}">{ch:+.1f}%</span>'


def kpi(title, value):
    return (f'<div class="kpi"><div class="kpi-top"><span class="kpi-title">{title}</span>'
            f'</div><div class="kpi-mid"><div>'
            f'<div class="kpi-value">{value}</div></div></div></div>')


def to_ist(v):
    try:
        return (datetime.fromisoformat(str(v)) + timedelta(hours=5, minutes=30)).strftime('%d %b, %H:%M IST')
    except Exception:
        return esc(v)


def show_dashboard():
    display=html.escape(st.session_state.get('display_name','there'))
    st.markdown(f'<div class="hero"><span class="eyebrow">{greeting().upper()}</span><h2>Hi {display}, welcome back.</h2><p>Monitor, ensure and improve the reliability of your data pipelines.</p></div>',unsafe_allow_html=True)
    service=SourceService()
    sources={r['source_id']:r['source_name'] for r in service.sources()}
    a,b,c,d=st.columns([2,3,1,1])
    days=a.selectbox('Date range',[7,30,90],format_func=lambda n:f'Last {n} days')
    source=b.selectbox('Data source',[None,*sources],format_func=lambda x:sources.get(x,'All sources'))
    c.button('Refresh',key='ds45_refresh')
    d.button('Add Source',on_click=go,args=('Data Sources',),key='ds45_add')
    with st.spinner('Loading live metadata...'):
        data=dashboard_data(days,source)
    m=data['metrics']; mp=data.get('metrics_prev') or {}
    health=m['health']
    k1,k2,k3,k4=st.columns(4)
    with k1:
        st.markdown(kpi('Data Health','—' if health is None else f'{float(health):.1f}%'),unsafe_allow_html=True)
    with k2:
        st.markdown(kpi('Monitoring Runs',m['runs']),unsafe_allow_html=True)
    with k3:
        st.markdown(kpi('Failed Checks',m['failed']),unsafe_allow_html=True)
    with k4:
        st.markdown(kpi('Critical Issues',m['critical']),unsafe_allow_html=True)
    if not m['runs']: st.info('No monitoring runs in this period. Register a dataset to prepare for monitoring.')
    # Recent alerts — full-width lite table
    with st.container(border=True):
        st.markdown('<div class="card-head"><span class="card-title">Recent Alerts</span><span class="chip">Latest 10</span></div>',unsafe_allow_html=True)
        if data['alerts']:
            rows=''
            for al in data['alerts']:
                sev=(al.get('severity') or 'info').strip().lower()
                cls='critical' if sev=='critical' else 'high' if sev=='high' else 'medium' if sev=='medium' else 'info'
                title=str(al.get('title') or '—')
                letter=esc(title[:1].upper() or '·')
                status=(al.get('status') or 'Open').strip()
                done=status.lower() not in ('open','new','acknowledged')
                rows+=(f'<tr><td class="lt-date">{to_ist(al.get("detected_at"))}</td>'
                       f'<td class="lt-title"><span class="avatar">{letter}</span>{esc(title)}</td>'
                       f'<td><span class="pill p-{cls}">{esc(sev.title())}</span></td>'
                       f'<td><span class="pill {"p-done" if done else "p-open"}">{esc(status)}</span></td></tr>')
            st.markdown('<table class="lite-table"><thead><tr><th>Date</th><th>Missing Values</th><th>Level</th><th>Status</th></tr></thead><tbody>'+rows+'</tbody></table>',unsafe_allow_html=True)
        else: st.caption('No alerts in this period. 🎉')
    # Bottom cards: sources + upcoming schedules
    b1,b2=st.columns(2)
    with b1:
        with st.container(border=True):
            st.markdown(f'<div class="card-head"><span class="card-title">Data Sources</span><span class="chip">{len(data["sources"])} source(s)</span></div>',unsafe_allow_html=True)
            if data['sources']:
                rows=''
                for s in data['sources']:
                    ok=(s.get('status') or '').lower()=='active'
                    dot=f'<span class="sdot" style="background:{"#1e9e6a" if ok else "#b9c6d4"}"></span>'
                    rows+=(f'<div class="row-item"><div class="row-main"><div class="row-title">{dot}{esc(s.get("source_name"))}</div>'
                           f'<div class="row-sub">{esc(s.get("status"))}</div></div>'
                           f'<div class="row-right">{s.get("datasets",0)} dataset(s)</div></div>')
                st.markdown(rows,unsafe_allow_html=True)
            else: st.caption('No registered sources.')
            st.button('Manage sources',on_click=go,args=('Data Sources',))
    with b2:
        with st.container(border=True):
            st.markdown('<div class="card-head"><span class="card-title">Upcoming Monitoring</span><span class="chip">Times in IST</span></div>',unsafe_allow_html=True)
            if data['upcoming']:
                rows=''
                for u in data['upcoming']:
                    t=(u.get('trigger_type') or '').strip()
                    cls='arrival' if t.lower().startswith('data') else 'daily'
                    label='Data arrival' if cls=='arrival' else t or 'Daily'
                    rows+=(f'<div class="row-item"><div class="row-main"><div class="row-title">{esc(u.get("table_name"))}</div>'
                           f'<div class="row-sub"><span class="tag {cls}">{esc(label)}</span></div></div>'
                           f'<div class="row-right">{to_ist(u.get("next_run_at"))}</div></div>')
                st.markdown(rows,unsafe_allow_html=True)
            else: st.caption('No active schedules yet.')
            st.button('Manage schedules',on_click=go,args=('Monitoring',))
