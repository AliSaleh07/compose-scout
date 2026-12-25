import uuid
from datetime import timedelta

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import RefreshToken, User, now

hasher = PasswordHasher()
bearer = HTTPBearer(auto_error=False)
DUMMY_HASH = hasher.hash("timing-equaliser")


def check_password(stored: str | None, password: str) -> bool:
    """Always does one verification, so a missing account takes as long as a wrong password."""
    try:
        return hasher.verify(stored or DUMMY_HASH, password) and stored is not None
    except (VerificationError, InvalidHashError):
        return False


def _encode(payload: dict, key: str) -> str:
    return jwt.encode(payload, key, algorithm="HS256")


def access_token(user: User) -> str:
    t = now()
    return _encode({"sub": str(user.id), "typ": "access", "iat": t,
                    "exp": t + timedelta(minutes=settings().access_minutes)}, settings().secret_key)


def issue_refresh(db: Session, user: User) -> str:
    jti, exp = str(uuid.uuid4()), now() + timedelta(days=settings().refresh_days)
    db.add(RefreshToken(jti=jti, user_id=user.id, expires_at=exp))
    return _encode({"sub": str(user.id), "typ": "refresh", "jti": jti, "exp": exp}, settings().secret_key)


def decode(token: str, typ: str) -> dict:
    try:
        data = jwt.decode(token, settings().secret_key, algorithms=["HS256"], options={"require": ["exp", "sub"]})
    except jwt.PyJWTError:
        raise HTTPException(401, "الجلسة انتهت. سجّل دخول تاني.")
    if data.get("typ") != typ:
        raise HTTPException(401, "نوع الـ token غلط.")
    return data


def lab_ticket(session_id: str) -> str:
    """Single-use, 30-second ticket for the terminal WebSocket. Signed with a key only labs use."""
    return _encode({"sid": session_id, "jti": uuid.uuid4().hex, "aud": "lab-terminal",
                    "exp": now() + timedelta(seconds=30)}, settings().lab_ticket_key)


def current_user(cred: HTTPAuthorizationCredentials | None = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not cred:
        raise HTTPException(401, "محتاج تسجّل دخول.")
    user = db.get(User, int(decode(cred.credentials, "access")["sub"]))
    if not user:
        raise HTTPException(401, "الحساب مش موجود.")
    return user


def admin_user(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(403, "الصفحة دي للأدمن بس.")
    return user
