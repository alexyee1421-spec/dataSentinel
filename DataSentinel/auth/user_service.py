"""Register the session-authenticated application account."""
from database.database_service import DatabaseService
from database.repositories import Repositories
from auth.auth_service import session_user


def register_current_user(db=None):
    user = session_user()
    if not user:
        raise PermissionError('Authentication required')
    repo = Repositories(str(user['user_id']), db=db or DatabaseService())
    repo._active()
    return repo
