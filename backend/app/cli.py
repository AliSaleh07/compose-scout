"""python -m app.cli seed [--force] | bootstrap | reset-password EMAIL"""
import getpass
import sys

from sqlalchemy import delete, func, select

from .config import settings
from .content import import_bundle, load_dir
from .db import SessionLocal
from .models import RefreshToken, User
from .security import hasher


def seed(force: bool = False):
    with SessionLocal() as db:
        stats = import_bundle(db, load_dir(settings().content_dir), keep_edited=not force)
        db.commit()
    print("content:", stats)


def bootstrap():
    s = settings()
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(User)):
            return print("accounts exist, nothing to create")
        if not s.admin_email or len(s.admin_password) < 12:
            return print("no account yet: set ACADEMY_ADMIN_EMAIL and ACADEMY_ADMIN_PASSWORD (12+ characters)")
        db.add(User(email=s.admin_email.strip().lower(), password_hash=hasher.hash(s.admin_password), is_admin=True, name="", settings={}))
        db.commit()
        print("admin account created")


def reset_password(email: str):
    pw = getpass.getpass("New password (12+ characters): ")
    if len(pw) < 12:
        sys.exit("too short")
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email.lower())) or sys.exit("no such account")
        user.password_hash = hasher.hash(pw)
        db.execute(delete(RefreshToken).where(RefreshToken.user_id == user.id))
        db.commit()
    print("password changed, all sessions ended")


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["seed", *rest]: seed("--force" in rest)
        case ["bootstrap"]: bootstrap()
        case ["reset-password", email]: reset_password(email)
        case _: sys.exit(__doc__)
