import base64
from datetime import datetime

import streamlit as st
from pathlib import Path

def greeting():
    h=datetime.now().hour
    return 'Good morning' if h<12 else ('Good afternoon' if h<17 else 'Good evening')

def apply_theme():
    st.markdown('''<style>
    :root{--navy:#0d263d;--navy2:#17354e;--accent:#f46902;--ink:#0d263d;--muted:#5b6b7c;--line:#e6ecf3;--bg:#f4f7fb}
    .stApp{background:var(--bg);color:var(--ink)}
    .block-container{padding-top:1.5rem;max-width:1600px}
    [data-testid="stHeader"]{background:rgba(244,247,251,0)}
    [data-testid="stSidebar"]{background:linear-gradient(180deg,#0d263d,#0a1e31)}
    [data-testid="stSidebar"] *{color:#c9d7e5}
    [data-testid="stSidebar"] button{background:transparent;border:0;border-radius:14px;text-align:left;font-weight:600;padding:9px 16px;margin:2px 0;transition:background .15s ease,color .15s ease}
    [data-testid="stSidebar"] button p{color:inherit}
    [data-testid="stSidebar"] button:hover{background:#17354e;color:#fff}
    [data-testid="stSidebar"] button[kind="primary"]{background:#1b3a55;color:#fff;box-shadow:inset 3px 0 0 #f46902}
    .brand-card{background:#fff;border-radius:16px;padding:12px 14px;display:block;margin:4px 2px 16px;box-shadow:0 10px 24px rgba(0,0,0,.28)}
    .brand-card img{width:100%;height:auto;display:block;object-fit:contain}
    .brand-name{color:#0d263d;font-weight:800;font-size:17px;line-height:1.15}
    .brand-sub{color:#f46902;font-size:11.5px;font-weight:700;letter-spacing:.3px}
    .nav-label{color:#7e93a9;font-size:11px;letter-spacing:2px;font-weight:700;margin:4px 8px 6px}
    .side-tagline{color:#9db1c4;font-size:16px;font-weight:600;line-height:1.3;margin-top:22px}
    .side-tagline em{color:#f4a05a}
    .page-head .eyebrow{color:#f46902;font-size:13px;font-weight:700;letter-spacing:.4px}
    .page-head h2{margin:2px 0 0;font-size:27px;font-weight:800;color:#0d263d}
    .date-chip{background:#fff;border:1px solid var(--line);border-radius:14px;padding:11px 18px;color:var(--muted);font-weight:600;white-space:nowrap;box-shadow:0 2px 10px rgba(13,38,61,.05);display:inline-block}
    .date-chip.compact{padding:6px 12px;font-size:12px;border-radius:10px}
    .topbar{display:flex;align-items:center;gap:12px;margin-bottom:10px}
    .topbar .app-name{color:#f46902;font-size:11.5px;font-weight:700;letter-spacing:1.2px;text-transform:uppercase;white-space:nowrap}
    .topbar-v2{width:100%;margin:0;display:flex;align-items:center;gap:20px;min-width:0}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2){background:#ffffff;border-radius:16px;box-shadow:0 6px 18px rgba(0,0,0,.14);padding:14px 26px;margin-bottom:18px;align-items:center !important;gap:16px;flex-wrap:nowrap !important}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stMarkdown"]{margin-bottom:0 !important}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stElementContainer"]{margin:0 !important;display:flex;align-items:center;height:100%}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stHorizontalBlock"]{margin:0 !important;gap:12px !important;align-items:center !important}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2)>[data-testid="column"]{margin:0 !important;display:flex !important;align-items:center !important;min-width:0 !important;flex-wrap:nowrap !important;overflow:visible}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) iframe{width:100%;display:block;margin:0;max-width:100%}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) button[kind="secondary"]{white-space:nowrap !important;min-width:fit-content;overflow:visible}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) button[kind="secondary"] p{white-space:nowrap !important;overflow:visible !important;text-overflow:clip !important;margin:0}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stMarkdown"] p,div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stMarkdownContainer"] p{margin:0 !important;padding:0 !important}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stButton"]{margin:0 !important;padding:0 !important}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stBaseButton-secondary"]{margin:0 !important}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stElementContainer"]>div{margin:0 !important}
    div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stMarkdown"],div[data-testid="stHorizontalBlock"]:has(.topbar-v2) [data-testid="stButton"]{display:flex;align-items:center;height:100%}
    .tb-brand{display:flex;flex-direction:column;align-items:flex-start;justify-content:center;flex:0 1 auto;min-width:0}
    .tb-clock-txt{margin:0 auto;background:#fff;border:1px solid #e6ecf3;border-radius:999px;padding:8px 18px;color:#5b6b7c;font-weight:600;font-size:12.5px;white-space:nowrap;box-shadow:0 2px 10px rgba(13,38,61,.05)}
    .tb-brand .tb-name{color:#033c67;font-weight:800;font-size:22px;line-height:1.2;white-space:nowrap;margin:0}
    .tb-brand .tb-slogan{color:#f46902;font-size:9.5px;font-weight:700;letter-spacing:.8px;text-transform:uppercase;margin:4px 0 0;white-space:nowrap;overflow:visible}
    .tb-user{display:flex;align-items:center;gap:10px;justify-content:flex-end;white-space:nowrap}
    .tb-avatar{width:38px;height:38px;border-radius:50%;background:#033c67;color:#fff;display:inline-flex;align-items:center;justify-content:center;font-weight:800;font-size:15px;flex:0 0 auto}
    .tb-username{color:#033c67;font-weight:700;font-size:14px;white-space:nowrap}
    .topbar .divider{color:#d8e2ec;font-size:16px}
    .topbar h2{font-size:18px;font-weight:800;margin:0;color:#0d263d;white-space:nowrap}
    .brand-card.compact img{width:180px}
    .brand-card.flat{margin:0;padding:8px 12px;box-shadow:0 4px 14px rgba(13,38,61,.08);border:1px solid var(--line)}
    .brand-card.flat img{width:150px}
    body:has(.auth-head) .stApp{background:#ffffff}
    body:has(.auth-head) .block-container{padding-top:6vh;max-width:1040px}
    div[data-testid="column"]:has(.auth-head){background:#ffffff;border:1px solid #e8eef5;border-radius:26px;box-shadow:0 26px 65px rgba(3,60,103,.13);padding:60px 90px 48px;margin-top:2vh;min-height:74vh;display:flex;flex-direction:column;justify-content:center}
    .brand-tile{background:#fff;border:1px solid #eef2f7;border-radius:20px;box-shadow:0 10px 26px rgba(3,60,103,.09);width:170px;margin:0 auto 18px;padding:22px 18px;display:flex;justify-content:center}
    .brand-tile img{width:100%;height:auto;object-fit:contain}
    div[data-testid="column"]:has(.auth-head) [data-testid="stMarkdown"]{width:100%}
    .brand-lockup{width:max-content;max-width:100%;margin:0 auto;text-align:center}
    .brand-lockup.dark{margin:8px 6px 16px}
    .brand-logo{width:280px;max-width:100%;display:block;margin:0 auto;height:auto}
    .brand-logo-tile{background:#fff;border-radius:14px;padding:12px 14px;box-shadow:0 8px 20px rgba(0,0,0,.25)}
    .brand-logo-tile .brand-logo{width:100%}
    .brand-lockup.dark .brand-name-center{color:#ffffff}
    .brand-lockup.dark .brand-sub-center{margin:6px 0 8px}
    .brand-name-center{color:#033c67;font-weight:800;font-size:34px;text-align:center;line-height:1.15;margin:0;white-space:nowrap}
    .brand-sub-center{color:#f46902;font-size:8px;font-weight:700;letter-spacing:.3px;text-transform:uppercase;text-align:center;margin:7px 0 26px;white-space:nowrap;overflow:hidden}
    .auth-head{text-align:center;margin-bottom:28px}
    .auth-head h2{color:#033c67;font-size:34px;font-weight:800;margin:0 0 8px}
    .auth-head .auth-sub{color:#8fa3b5;font-size:12px;letter-spacing:1.6px;text-transform:uppercase;margin:0}
    div[data-testid="column"]:has(.auth-head) [data-testid="stTextInput"] input,div[data-testid="column"]:has(.auth-head) [data-baseweb="select"]>div{border-radius:999px !important;background:#f6f8fb;border:1px solid #e3ebf3}
    div[data-testid="column"]:has(.auth-head) [data-testid="stTextInput"] input:focus{border-color:#f18a31 !important;box-shadow:0 0 0 2px rgba(241,138,49,.18) !important}
    div[data-testid="column"]:has(.auth-head) button[kind="primary"]{background:#f46902;border-radius:999px !important;font-weight:700}
    div[data-testid="column"]:has(.auth-head) button[kind="secondary"]{border-radius:999px !important;font-weight:700;border:1px solid #d8e2ec;color:#033c67;background:#fff}
    .forgot{color:#f18a31;text-align:center;font-size:14px;font-weight:600;margin:12px 0 0}
    .auth-foot{color:#5b6b7c;text-align:center;font-size:14px;margin:22px 0 10px}
    .otp-note{color:#5b6b7c;text-align:center;font-size:13px;margin:-16px 0 20px}
    @keyframes rise{from{opacity:0;transform:translateY(12px)}to{opacity:1;transform:none}}
    .hero{background:linear-gradient(120deg,#0d263d,#12314c 55%,#1a3a57);color:#fff;border-radius:24px;padding:30px 34px;margin-bottom:18px;position:relative;overflow:hidden;animation:rise .45s ease both}
    .hero:before{content:'';position:absolute;right:-90px;top:-110px;width:300px;height:300px;border-radius:50%;background:rgba(244,105,2,.14)}
    .hero:after{content:'';position:absolute;right:60px;bottom:-140px;width:230px;height:230px;border-radius:50%;background:rgba(255,255,255,.05)}
    .hero .eyebrow{color:#f4a05a;font-weight:700;font-size:13px;letter-spacing:2px}
    .hero h2{color:#fff;font-size:30px;font-weight:800;margin:8px 0 0;position:relative}
    .hero p{color:#c9d7e5;margin:10px 0 0;font-size:15px;position:relative}
    [data-testid="stMetric"]{background:#fff;border:1px solid var(--line);border-radius:18px;padding:18px 20px;box-shadow:0 4px 14px rgba(13,38,61,.06);transition:transform .15s ease,box-shadow .15s ease;animation:rise .45s ease both}
    [data-testid="stMetric"]:hover{transform:translateY(-3px);box-shadow:0 10px 24px rgba(13,38,61,.1)}
    [data-testid="stMetric"] label p{color:var(--muted);font-weight:600}
    [data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border:1px solid var(--line);border-radius:20px;box-shadow:0 4px 14px rgba(13,38,61,.05)}
    h1,h2,h3{color:#033c67}
    button[kind="primary"]{background:#f46902;border:0;border-radius:12px;font-weight:700}
    button[kind="secondary"]{border-radius:12px;border:1px solid #d8e2ec}
    [data-testid="stPopover"] button{border-radius:999px;border:1px solid #d8e2ec;background:#fff;box-shadow:0 2px 8px rgba(13,38,61,.05)}
    [data-testid="stSelectbox"] [data-baseweb="select"]>div{border-radius:12px}
    [data-testid="stDataFrame"]{border-radius:14px}
    .sev-badge{display:inline-block;border-radius:999px;padding:3px 12px;font-size:10.5px;font-weight:700;letter-spacing:.6px;text-transform:uppercase;color:#fff;margin-right:6px;white-space:nowrap}
    .sev-critical{background:#c0392b}
    .sev-high{background:#e67e22}
    .sev-medium{background:#c9a227}
    .sev-info{background:#2e86c1}
    /* Dashboard reference-style cards (DataPattern company palette) */
    .kpi{background:#fff;border:1px solid var(--line);border-radius:16px;padding:13px 16px;box-shadow:0 6px 18px rgba(13,38,61,.06);height:104px;display:flex;flex-direction:column;justify-content:space-between;box-sizing:border-box;overflow:hidden;margin-bottom:16px;animation:rise .5s cubic-bezier(.22,.61,.36,1) both}
    .kpi-top{display:flex;justify-content:space-between;align-items:center}
    .kpi-title{color:#5b6b7c;font-weight:600;font-size:12px}
    .kpi-dots{color:#b9c6d4;font-weight:800;letter-spacing:2px}
    .kpi-mid{display:flex;justify-content:space-between;align-items:center;gap:10px;margin-top:4px;min-height:0}
    .kpi-value{color:#033c67;font-size:24px;font-weight:800;line-height:1.1}
    .kpi-sub{margin-top:4px;font-size:11px;color:#8fa3b5;white-space:nowrap}
    .kpi-sub em{font-style:normal;color:#a9b8c6}
    .delta{font-weight:700;font-size:11px;border-radius:999px;padding:2px 8px;margin-right:4px}
    .delta.up{color:#1e9e6a;background:rgba(30,158,106,.12)}
    .delta.down{color:#d64545;background:rgba(214,69,69,.12)}
    .delta.flat{color:#8fa3b5;background:#f1f5f9}
    .spark{display:none}
    .spark i{display:none}
    .donut{width:0;height:0;display:none}
    [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]:nth-child(2) .kpi{animation-delay:.06s}
    [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]:nth-child(3) .kpi{animation-delay:.12s}
    [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]:nth-child(4) .kpi{animation-delay:.18s}
    .donut{width:64px;height:64px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex:0 0 auto;position:relative}
    .donut:before{content:'';position:absolute;inset:7px;background:#fff;border-radius:50%}
    .donut b{position:relative;color:#033c67;font-size:13px;font-weight:800}
    .card-head{display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;gap:10px}
    .card-title{color:#033c67;font-weight:800;font-size:17px;margin:0}
    .chip{background:#f6f8fb;border:1px solid #e3ebf3;border-radius:999px;padding:4px 12px;color:#5b6b7c;font-size:12px;font-weight:600;white-space:nowrap}
    .row-item{display:flex;align-items:center;gap:12px;padding:9px 0;border-bottom:1px solid #f1f5f9}
    .row-item:last-child{border-bottom:0}
    .date-circle{width:38px;height:38px;border-radius:12px;background:#eef3f9;color:#033c67;font-weight:700;font-size:10px;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1.15;flex:0 0 auto}
    .date-circle b{font-size:14px;font-weight:800}
    .row-main{flex:1;min-width:0}
    .row-title{color:#033c67;font-weight:700;font-size:13.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .row-sub{color:#8fa3b5;font-size:11.5px;margin-top:2px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .sdot{width:8px;height:8px;border-radius:50%;display:inline-block;margin-right:6px;flex:0 0 auto}
    .row-right{color:#5b6b7c;font-size:12px;font-weight:600;white-space:nowrap}
    .tag{border-radius:999px;padding:2px 10px;font-size:10.5px;font-weight:700;letter-spacing:.4px;text-transform:uppercase}
    .tag.daily{background:rgba(3,60,103,.1);color:#033c67}
    .tag.arrival{background:rgba(244,105,2,.12);color:#f46902}
    .lite-table{width:100%;border-collapse:collapse;font-size:13px}
    .lite-table th{text-align:left;color:#7a8a99;font-weight:600;font-size:12px;padding:12px 14px;border-bottom:1px solid #eef2f6;background:#fbfcfe;white-space:nowrap}
    .lite-table td{padding:13px 14px;border-bottom:1px solid #f2f5f8;color:#33475b;vertical-align:middle}
    .lite-table tr:last-child td{border-bottom:0}
    .lite-table .lt-title{font-weight:600;color:#033c67;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
    .lite-table .lt-date{color:#7a8a99;white-space:nowrap}
    .avatar{width:28px;height:28px;border-radius:9px;background:#eef3f9;color:#033c67;font-weight:700;font-size:12px;display:inline-flex;align-items:center;justify-content:center;margin-right:10px;vertical-align:middle}
    .lite-table tbody tr{transition:background .15s ease}
    .lite-table tbody tr:hover{background:#f6fafd}
    .pill{display:inline-flex;align-items:center;gap:5px;border-radius:8px;padding:3px 10px;font-size:11.5px;font-weight:600;white-space:nowrap;transition:transform .15s ease,box-shadow .15s ease}
    .pill:hover{transform:translateY(-1px);box-shadow:0 2px 6px rgba(13,38,61,.08)}
    .pill i{font-style:normal;opacity:.5;font-size:10px}
    .p-critical{background:#fde8e8;color:#c0392b}
    .p-high{background:#fdeee0;color:#e67e22}
    .p-medium{background:#faf3d9;color:#b8912a}
    .p-info{background:#e3f0fb;color:#2e86c1}
    .p-open{background:#fdeee0;color:#f46902}
    .p-done{background:#e2f5ec;color:#1e9e6a}
    [data-testid="stHorizontalBlock"]>[data-testid="stColumn"]>[data-testid="stVerticalBlockBorderWrapper"]{min-height:300px}
    /* Top bar: compact Sign Out + bell on one horizontal line (scoped to the row that holds the clock iframe) */
    [data-testid="stHorizontalBlock"]:has(iframe) [data-testid="stBaseButton-secondary"],[data-testid="stHorizontalBlock"]:has(iframe) .stButton>button,[data-testid="stHorizontalBlock"]:has(iframe) button[kind="secondary"]{min-height:0;height:42px;padding:0 22px;font-size:13.5px;font-weight:600;border-radius:12px;box-shadow:none;line-height:1.2}
    [data-testid="stHorizontalBlock"]:has(iframe)>[data-testid="stColumn"]{align-items:center}
    </style>''',unsafe_allow_html=True)
def show_brand_lockup(dark=False):
    assets=Path(__file__).resolve().parents[1]/'assets'
    logo=assets/'datasentinel_logo.png'
    if logo.exists():
        img=base64.b64encode(logo.read_bytes()).decode()
        inner=f'<img class="brand-logo" src="data:image/png;base64,{img}" alt="DataSentinel - Data Monitoring and Observability Platform"/>'
        if dark:
            st.markdown(f'<div class="brand-lockup dark"><div class="brand-logo-tile">{inner}</div></div>',unsafe_allow_html=True)
        else:
            st.markdown(f'<div class="brand-lockup">{inner}</div>',unsafe_allow_html=True)
        return
    cls='brand-lockup dark' if dark else 'brand-lockup'
    st.markdown(f'''<div class="{cls}"><div class="brand-name-center">DataSentinel</div><div class="brand-sub-center">Data Monitoring &amp; Observability Platform</div></div>''',unsafe_allow_html=True)


def show_company_logo(compact=False,tile=False,flat=False):
    assets=Path(__file__).resolve().parents[1]/'assets'
    logo=assets/'datapattern_logo.png'
    img=base64.b64encode(logo.read_bytes()).decode()
    tag=f'<img src="data:image/png;base64,{img}" alt="DataPattern - Ensure Transformation"/>'
    if tile:
        st.markdown(f'''<div class="brand-tile">{tag}</div><div class="brand-name-center">DataSentinel</div><div class="brand-sub-center">Ensure Transformation</div>''',unsafe_allow_html=True)
    else:
        cls='brand-card'+(' compact' if compact else '')+(' flat' if flat else '')
        st.markdown(f'''<div class="{cls}">{tag}</div>''',unsafe_allow_html=True)
