"""Email + password authentication backed by the users metadata table."""
import hashlib
import logging
import os
import re
import secrets
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from uuid import uuid4

try:
    import streamlit as st
except ImportError:  # Scheduled monitoring worker: no UI runtime available.
    st = None
from database.database_service import DatabaseService

ROLES = ['Viewer', 'Admin', 'Data Engineer']
_EMAIL = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def _hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return f'{salt}${hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 120000).hex()}'


def _verify_password(password, stored):
    if not stored or '$' not in stored:
        return False
    salt = stored.split('$', 1)[0]
    return secrets.compare_digest(_hash_password(password, salt), stored)


def ensure_password_column():
    db = DatabaseService()
    try:
        db.execute(f"ALTER TABLE {db.table('users')} ADD COLUMN password_hash STRING")
    except Exception:
        pass  # Column already exists.


def login(email, password):
    email = (email or '').strip().lower()
    if not email or not password:
        return None, 'Enter your email and password.'
    rows = DatabaseService().query(
        f"SELECT * FROM {DatabaseService.table('users')} WHERE lower(email) = ? AND is_active = true LIMIT 2", (email,))
    if not rows:
        return None, 'No active account found for this email.'
    user = rows[0]
    if not _verify_password(password, user.get('password_hash')):
        return None, 'Incorrect password.'
    DatabaseService().execute(
        f"UPDATE {DatabaseService.table('users')} SET last_login_at = current_timestamp() WHERE user_id = ?",
        (user['user_id'],))
    return user, None


def signup(name, email, password, role):
    name = (name or '').strip()
    email = (email or '').strip().lower()
    if not name:
        return None, 'Enter your name.'
    if not _EMAIL.match(email):
        return None, 'Enter a valid email address.'
    if len(password or '') < 8:
        return None, 'Password must be at least 8 characters.'
    if role not in ROLES:
        return None, 'Choose a role.'
    db = DatabaseService()
    rows = db.query(f"SELECT * FROM {db.table('users')} WHERE lower(email) = ? LIMIT 2", (email,))
    if rows:
        user = rows[0]
        if user.get('password_hash'):
            return None, 'An account with this email already exists. Please login.'
        # Workspace-registered user claiming the account with a password.
        db.execute(
            f"UPDATE {db.table('users')} SET display_name = ?, password_hash = ?, role = ?, is_active = true, last_login_at = current_timestamp() WHERE user_id = ?",
            (name, _hash_password(password), role, user['user_id']))
        return db.query(f"SELECT * FROM {db.table('users')} WHERE user_id = ?", (user['user_id'],))[0], None
    uid = str(uuid4())
    db.execute(
        f"INSERT INTO {db.table('users')} (user_id, email, display_name, role, is_active, password_hash, created_at, last_login_at) VALUES (?, ?, ?, ?, true, ?, current_timestamp(), current_timestamp())",
        (uid, email, name, role, _hash_password(password)))
    return db.query(f"SELECT * FROM {db.table('users')} WHERE user_id = ?", (uid,))[0], None


def session_user():
    if st is None:  # Worker context: no UI session; require_write allows workers.
        return None
    user = st.session_state.get('session_user')
    return user if user and st.session_state.get('session_active') else None


def end_session():
    st.session_state.clear()


def current_role():
    user = session_user()
    return (user or {}).get('role') or 'Viewer'


def require_write():
    # Server-side workers (the scheduled monitoring job) have no UI session and are allowed.
    user = session_user()
    if user and user.get('role') == 'Viewer':
        raise PermissionError('Viewer role is read-only. Ask an Admin or Data Engineer to make changes.')


def require_admin():
    if current_role() != 'Admin':
        raise PermissionError('Administrator role required.')


RESET_MINUTES = 10


def _app_url():
    return (os.getenv('DATABRICKS_APP_URL') or 'https://datasentinel-7474655951112194.aws.databricksapps.com').rstrip('/')


def _send_otp_email(to, otp):
    host = os.getenv('SMTP_HOST')
    if not host:
        logging.warning('SMTP not configured (set SMTP_HOST/SMTP_PORT/SMTP_USER/SMTP_PASSWORD/SMTP_FROM app env vars). OTP for %s: %s', to, otp)
        return False
    port = int(os.getenv('SMTP_PORT', '587'))
    user = os.getenv('SMTP_USER')
    password = os.getenv('SMTP_PASSWORD')
    sender = os.getenv('SMTP_FROM') or user
    msg = MIMEMultipart('alternative')
    msg['Subject'] = 'DataSentinel Password Reset Code'
    msg['From'] = sender
    msg['To'] = to
    body = f'''<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#0d263d">
<h2 style="color:#033c67">DataSentinel Password Reset</h2>
<p>Use the verification code below to reset your password. It expires in {RESET_MINUTES} minutes.</p>
<p style="font-size:34px;font-weight:bold;letter-spacing:8px;color:#033c67;margin:18px 0">{otp}</p>
<p style="color:#5b6b7c;font-size:12px">If you did not request this, you can safely ignore this email.</p></div>'''
    msg.attach(MIMEText(body, 'html'))
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port) as s:
                if user:
                    s.login(user, password)
                s.sendmail(sender, [to], msg.as_string())
        else:
            with smtplib.SMTP(host, port) as s:
                s.starttls()
                if user:
                    s.login(user, password)
                s.sendmail(sender, [to], msg.as_string())
        return True
    except Exception:
        logging.exception('Failed to send reset email to %s', to)
        return False


def _ensure_reset_columns():
    db = DatabaseService()
    for ddl in (f"ALTER TABLE {db.table('users')} ADD COLUMN reset_token STRING",
                f"ALTER TABLE {db.table('users')} ADD COLUMN reset_expires TIMESTAMP"):
        try:
            db.execute(ddl)
        except Exception:
            pass  # Column already exists.


def request_password_reset(email):
    email = (email or '').strip().lower()
    if not _EMAIL.match(email):
        return None, 'Enter a valid email address.'
    _ensure_reset_columns()
    db = DatabaseService()
    rows = db.query(
        f"SELECT user_id FROM {db.table('users')} WHERE lower(email) = ? AND is_active = true LIMIT 2", (email,))
    if rows:
        otp = f'{secrets.randbelow(1000000):06d}'
        db.execute(
            f"UPDATE {db.table('users')} SET reset_token = ?, reset_expires = timestampadd(MINUTE, {RESET_MINUTES}, current_timestamp()) WHERE user_id = ?",
            (_hash_password(otp), rows[0]['user_id']))
        _send_otp_email(email, otp)
    # Generic response: never reveal whether the account exists.
    return email, None


def reset_password(email, otp, new_password):
    if len(new_password or '') < 8:
        return None, 'Password must be at least 8 characters.'
    otp = (otp or '').strip()
    if not re.fullmatch(r'\d{6}', otp):
        return None, 'Enter the 6-digit code sent to your email.'
    email = (email or '').strip().lower()
    _ensure_reset_columns()
    db = DatabaseService()
    rows = db.query(
        f"SELECT user_id, reset_token FROM {db.table('users')} WHERE lower(email) = ? AND reset_token IS NOT NULL AND reset_expires > current_timestamp() LIMIT 2", (email,))
    if not rows:
        return None, 'No active reset request for this email. Please request a new OTP.'
    if not _verify_password(otp, rows[0]['reset_token']):
        return None, 'Incorrect OTP. Please try again.'
    db.execute(
        f"UPDATE {db.table('users')} SET password_hash = ?, reset_token = NULL, reset_expires = NULL WHERE user_id = ?",
        (_hash_password(new_password), rows[0]['user_id']))
    return True, None
