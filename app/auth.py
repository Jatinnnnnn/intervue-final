"""Salted PBKDF2 password hashing and revocable sessions stored in the database."""
import hashlib
import hmac
import secrets
from datetime import timedelta

from fastapi import HTTPException, Request, Response

from .config import COOKIE_SAMESITE, COOKIE_SECURE, SESSION_HOURS
from .database import db
from .models import AuthSession, User, utcnow

COOKIE = 'intervue_session'
ITERATIONS = 600_000


def hash_password(password):
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), ITERATIONS).hex()
    return f'pbkdf2_sha256${ITERATIONS}${salt}${digest}'


def verify_password(password, encoded):
    try:
        kind, count, salt, expected = encoded.split('$')
        if kind != 'pbkdf2_sha256':
            return False
        actual = hashlib.pbkdf2_hmac('sha256', password.encode(), bytes.fromhex(salt), int(count)).hex()
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError, AttributeError):
        return False


# Used for unknown accounts too, reducing simple account-existence timing leaks.
DUMMY_HASH = hash_password(secrets.token_urlsafe(32))


def token_digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(user_id, response: Response):
    """New random token for the browser; only its SHA-256 hash is stored."""
    token = secrets.token_urlsafe(32)
    with db() as session:
        session.query(AuthSession).filter(AuthSession.expires_at < utcnow()).delete(synchronize_session=False)
        session.add(AuthSession(user_id=user_id, token_hash=token_digest(token),
                                expires_at=utcnow() + timedelta(hours=SESSION_HOURS)))
    response.set_cookie(COOKIE, token, max_age=SESSION_HOURS * 3600, httponly=True,
                        secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE, path='/')


def current_user(request: Request):
    """FastAPI dependency: returns {'id', 'name', 'email'} for the signed-in user."""
    token = request.cookies.get(COOKIE, '')
    with db() as session:
        row = (session.query(User.id, User.name, User.email)
               .join(AuthSession, AuthSession.user_id == User.id)
               .filter(AuthSession.token_hash == token_digest(token),
                       AuthSession.expires_at > utcnow(),
                       AuthSession.revoked_at.is_(None))
               .first())
    if not row:
        raise HTTPException(401, 'Please sign in to continue.')
    return {'id': row.id, 'name': row.name, 'email': row.email}


def clear_session(request, response):
    """Log out only this browser: delete its session row and the cookie."""
    with db() as session:
        session.query(AuthSession).filter(AuthSession.token_hash == token_digest(request.cookies.get(COOKIE, ''))).delete()
    response.delete_cookie(COOKIE, path='/', httponly=True, secure=COOKIE_SECURE, samesite=COOKIE_SAMESITE)
