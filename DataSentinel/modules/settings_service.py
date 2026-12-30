import json
import re
from uuid import uuid4
from zoneinfo import ZoneInfo
from database.repositories import now
from auth.auth_service import require_write

class SettingsService:
    def __init__(self, repo):
        self.repo = repo
        self.repo._active()

    def load(self):
        row = self.repo.get('user_settings', self.repo.user_id) or {}
        prefs = json.loads(row.get('preferences_json') or '{}')
        return {'timezone': row.get('timezone') or 'Asia/Kolkata',
                'email_notifications': bool(row.get('email_notifications', False)),
                'critical_alerts': bool(prefs.get('critical_alerts', True)),
                'report_format': 'PDF'}

    def audit(self, action, resource, rid):
        db = self.repo.db
        db.execute(f'''INSERT INTO {db.table('audit_logs')}
          (audit_id,user_id,action,resource_type,resource_id,status,details_json,created_at)
          VALUES (?,?,?,?,?,'SUCCESS',?,?)''',
          (str(uuid4()), self.repo.user_id, action, resource, rid, '{}', now()))

    def save(self, timezone, email_notifications, critical_alerts):
        require_write()
        ZoneInfo(timezone)
        old = self.repo.get('user_settings', self.repo.user_id) or {}
        prefs = json.loads(old.get('preferences_json') or '{}')
        prefs.update(report_format='PDF', critical_alerts=bool(critical_alerts))
        self.repo.save_settings({'timezone':timezone,'email_notifications':bool(email_notifications),
                                 'preferences_json':json.dumps(prefs)})
        self.audit('UPDATE','user_settings',self.repo.user_id)

    def recipients(self):
        return self.repo.db.query(f'''SELECT recipient_id,email,is_active FROM {self.repo.db.table('email_recipients')}
            WHERE user_id=? AND dataset_id IS NULL ORDER BY email''', (self.repo.user_id,))

    def add_recipient(self, email):
        require_write()
        email = email.strip().lower()
        if len(email)>254 or not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
            raise ValueError('Invalid email address')
        for row in self.recipients():
            if row['email'].lower()==email:
                if not row['is_active']:
                    self.repo.update('email_recipients',row['recipient_id'],{'is_active':True})
                    self.audit('ENABLE','email_recipients',row['recipient_id'])
                return
        rid=self.repo.create('email_recipients',{'email':email,'is_active':True})
        self.audit('CREATE','email_recipients',rid)

    def remove_recipient(self, rid):
        if not any(r['recipient_id']==rid for r in self.recipients()):
            raise PermissionError('Recipient not accessible')
        self.repo.delete('email_recipients',rid)
        self.audit('DISABLE','email_recipients',rid)
