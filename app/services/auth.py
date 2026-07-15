"""Auth helpers: bcrypt password check + JWT issue/verify.

Replaces NextAuth's credentials provider + JWT session strategy (src/lib/auth.ts)
with an equivalent Bearer-JWT flow consumed by the Streamlit UI.
"""

from datetime import datetime, timedelta, timezone

import bcrypt
from jose import JWTError, jwt

from app.config import settings

ALGORITHM = "HS256"
# Keep in sync with the cookie expiry in ui/auth_guard.py (COOKIE_EXPIRE_MINUTES).
TOKEN_EXPIRE_MINUTES = 30


def verify_password(plain_password: str, password_hash: str) -> bool:
    return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))


def hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt(rounds=10)).decode("utf-8")


def create_access_token(user_id: str, email: str, name: str, role: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(minutes=TOKEN_EXPIRE_MINUTES)
    payload = {"sub": user_id, "email": email, "name": name, "role": role, "exp": expire}
    return jwt.encode(payload, settings.nextauth_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.nextauth_secret, algorithms=[ALGORITHM])
    except JWTError:
        return None
