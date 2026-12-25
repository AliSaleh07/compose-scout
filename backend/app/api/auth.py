from datetime import timedelta

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from .. import security as sec
from ..config import settings
from ..db import get_db
from ..models import LoginFailure, RefreshToken, User, now

router = APIRouter(prefix="/api/auth", tags=["auth"])
COOKIE = "academy_refresh"
MAX_FAILURES, WINDOW = 5, timedelta(minutes=15)
ROTATION_GRACE = timedelta(seconds=10)  # two tabs refreshing together


class Login(BaseModel):
    email: str = Field(max_length=254)
    password: str = Field(max_length=200)


class Profile(BaseModel):
    name: str | None = Field(None, max_length=120)
    settings: dict | None = None


class PasswordChange(BaseModel):
    current: str = Field(max_length=200)
    new: str = Field(min_length=12, max_length=200)


def user_out(u: User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "is_admin": u.is_admin, "settings": u.settings}


def _session(db: Session, user: User, response: Response) -> dict:
    token = sec.issue_refresh(db, user)
    db.commit()
    response.set_cookie(COOKIE, token, httponly=True, secure=settings().cookie_secure, samesite="strict",
                        path="/api/auth", max_age=settings().refresh_days * 86400)
    return {"access_token": sec.access_token(user), "user": user_out(user)}


@router.post("/login")
def login(body: Login, request: Request, response: Response, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    ip = request.client.host if request.client else "?"
    keys, since = [f"ip:{ip}", f"email:{email}"], now() - WINDOW
    db.execute(delete(LoginFailure).where(LoginFailure.at < since))
    counts = dict(db.execute(select(LoginFailure.key, func.count()).where(LoginFailure.key.in_(keys)).group_by(LoginFailure.key)).all())
    if counts.get(keys[1], 0) >= MAX_FAILURES or counts.get(keys[0], 0) >= MAX_FAILURES * 4:
        raise HTTPException(429, "محاولات كتير غلط. جرّب بعد 15 دقيقة.")
    user = db.scalar(select(User).where(User.email == email))
    if not sec.check_password(user.password_hash if user else None, body.password):
        db.add_all(LoginFailure(key=k) for k in keys)
        db.commit()
        raise HTTPException(401, "الإيميل أو كلمة السر غلط.")
    db.execute(delete(LoginFailure).where(LoginFailure.key == keys[1]))
    return _session(db, user, response)


@router.post("/refresh")
def refresh(request: Request, response: Response, x_requested_with: str = Header(""), db: Session = Depends(get_db)):
    if x_requested_with != "academy":
        raise HTTPException(400, "Missing X-Requested-With header")
    raw = request.cookies.get(COOKIE)
    if not raw:
        raise HTTPException(401, "محتاج تسجّل دخول.")
    data = sec.decode(raw, "refresh")
    row = db.scalar(select(RefreshToken).where(RefreshToken.jti == data["jti"]).with_for_update())
    if not row:
        raise HTTPException(401, "الجلسة انتهت.")
    if row.revoked_at and now() - row.revoked_at > ROTATION_GRACE:
        # A rotated token came back: assume it leaked and end every session.
        db.execute(update(RefreshToken).where(RefreshToken.user_id == row.user_id, RefreshToken.revoked_at.is_(None))
                   .values(revoked_at=now() - 2 * ROTATION_GRACE))  # backdated: no grace for a killed session
        db.commit()
        raise HTTPException(401, "الجلسة اتلغت للأمان. سجّل دخول تاني.")
    row.revoked_at = row.revoked_at or now()
    db.execute(delete(RefreshToken).where(RefreshToken.expires_at < now()))
    return _session(db, db.get(User, row.user_id), response)


@router.post("/logout", status_code=204)
def logout(request: Request, response: Response, db: Session = Depends(get_db)):
    if raw := request.cookies.get(COOKIE):
        try:
            jti = sec.decode(raw, "refresh")["jti"]
            # Backdated past the grace window: a logged-out token must not refresh.
            db.execute(update(RefreshToken).where(RefreshToken.jti == jti).values(revoked_at=now() - 2 * ROTATION_GRACE))
            db.commit()
        except HTTPException:
            pass
    response.delete_cookie(COOKIE, path="/api/auth")


@router.get("/me")
def me(user: User = Depends(sec.current_user)):
    return user_out(user)


@router.patch("/me")
def update_me(body: Profile, user: User = Depends(sec.current_user), db: Session = Depends(get_db)):
    if body.name is not None:
        user.name = body.name.strip()
    if body.settings is not None:
        allowed = {"theme", "font_scale", "daily_minutes"}
        user.settings = {**user.settings, **{k: v for k, v in body.settings.items() if k in allowed}}
    db.commit()
    return user_out(user)


@router.post("/password")
def change_password(body: PasswordChange, response: Response, user: User = Depends(sec.current_user), db: Session = Depends(get_db)):
    if not sec.check_password(user.password_hash, body.current):
        raise HTTPException(400, "كلمة السر الحالية غلط.")
    user.password_hash = sec.hasher.hash(body.new)
    db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
    return _session(db, user, response)
