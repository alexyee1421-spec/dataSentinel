"""Gated SMTP email delivery for reports and alerts.

Configuration precedence: SMTP_* app environment variables first, then the
per-user SMTP configuration saved from the top-bar notification bell dialog
(user_settings.preferences_json 'smtp_json'). Saved passwords are never
echoed back to the UI.
"""
import json
import logging
import os
import re
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText


def _stored(repo):
    try:
        row = repo.get('user_settings', repo.user_id) or {}
        prefs = json.loads(row.get('preferences_json') or '{}')
        cfg = prefs.get('smtp_json')
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


def smtp_settings(repo=None):
    if os.getenv('SMTP_HOST'):
        return {'host': os.getenv('SMTP_HOST'),
                'port': int(os.getenv('SMTP_PORT', '587')),
                'user': os.getenv('SMTP_USER'),
                'password': os.getenv('SMTP_PASSWORD'),
                'sender': os.getenv('SMTP_FROM') or os.getenv('SMTP_USER'),
                'source': 'environment'}
    s = _stored(repo) if repo is not None else {}
    if s.get('host'):
        return {'host': s.get('host'), 'port': int(s.get('port') or 587),
                'user': s.get('user'), 'password': s.get('password'),
                'sender': s.get('sender') or s.get('user'), 'source': 'app'}
    return {'host': None, 'port': 587, 'user': None, 'password': None,
            'sender': None, 'source': 'none'}


def smtp_configured(repo=None):
    s = smtp_settings(repo)
    return bool(s.get('host') and s.get('sender'))


def save_smtp_settings(repo, host, port, user, password, sender):
    """Save per-user SMTP configuration from the in-app notification dialog."""
    from auth.auth_service import require_write
    require_write()
    host = (host or '').strip()
    if not host:
        raise ValueError('SMTP host is required')
    if not re.fullmatch(r'[A-Za-z0-9.-]+', host) or '.' not in host:
        raise ValueError(f'"{host}" is not a valid SMTP host. Example: smtp.gmail.com (not your email address)')
    sender = (sender or user or '').strip()
    if sender and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', sender):
        raise ValueError(f'"{sender}" is not a valid email address. The From address must be an email, not a name or street address')
    row = repo.get('user_settings', repo.user_id) or {}
    prefs = json.loads(row.get('preferences_json') or '{}')
    cfg = prefs.get('smtp_json') if isinstance(prefs.get('smtp_json'), dict) else {}
    cfg.update({'host': host, 'port': int(port), 'user': (user or '').strip(),
                'sender': sender})
    if password:
        cfg['password'] = password
    prefs['smtp_json'] = cfg
    repo.save_settings({'timezone': row.get('timezone') or 'Asia/Kolkata',
                        'email_notifications': bool(row.get('email_notifications')),
                        'preferences_json': json.dumps(prefs)})


def send_email(cfg, to, subject, html_body, attachment=None, attachment_name=None):
    """Send one email with cfg from smtp_settings(). Returns (True, None) or (False, error)."""
    if not cfg or not cfg.get('host') or not cfg.get('sender'):
        return False, 'SMTP is not configured'
    s = cfg
    msg = MIMEMultipart()
    msg['Subject'] = subject
    msg['From'] = s['sender']
    msg['To'] = to
    msg.attach(MIMEText(html_body, 'html'))
    if attachment:
        part = MIMEApplication(attachment, _subtype='pdf')
        part.add_header('Content-Disposition', 'attachment',
                        filename=attachment_name or 'report.pdf')
        msg.attach(part)
    try:
        if s['port'] == 465:
            with smtplib.SMTP_SSL(s['host'], s['port']) as c:
                if s['user']:
                    c.login(s['user'], s['password'])
                c.sendmail(s['sender'], [to], msg.as_string())
        else:
            with smtplib.SMTP(s['host'], s['port']) as c:
                c.starttls()
                if s['user']:
                    c.login(s['user'], s['password'])
                c.sendmail(s['sender'], [to], msg.as_string())
        return True, None
    except Exception as exc:
        logging.exception('Email delivery to %s failed', to)
        return False, str(exc)
