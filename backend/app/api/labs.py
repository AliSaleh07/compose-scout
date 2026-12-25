import uuid
from datetime import timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..models import Lab, LabSession, Track, User, now
from ..security import current_user, lab_ticket
from .learn import by_slug

router = APIRouter(prefix="/api/labs", tags=["labs"])


def runner(method: str, path: str, body: dict | None = None, timeout: float = 45) -> dict:
    s = settings()
    if not s.labs_enabled:
        raise HTTPException(503, "المعامل مقفولة على السيرفر ده. شغّل الـ labs profile زي ما مكتوب في دليل النشر.")
    try:
        r = httpx.request(method, s.lab_runner_url + path, json=body, timeout=timeout, headers={"Authorization": f"Bearer {s.lab_runner_token}"})
    except httpx.HTTPError:
        raise HTTPException(503, "خدمة المعامل مش بترد. راجع حالة lab-runner.")
    if r.status_code == 404:
        raise HTTPException(410, "بيئة المعمل انتهت. ابدأ واحدة جديدة.")
    if r.status_code >= 400:
        raise HTTPException(502, "خدمة المعامل رجّعت خطأ. التفاصيل في logs بتاعة lab-runner.")
    return r.json() if r.content else {}


def session_out(s: LabSession) -> dict:
    return {"id": s.id, "lab": s.lab_slug, "started_at": s.started_at, "expires_at": s.expires_at, "ended_at": s.ended_at,
            "passed_at": s.passed_at, "results": s.results, "checks": s.checks,
            "active": s.ended_at is None and s.expires_at > now()}


def _own(db: Session, user: User, sid: str, active: bool = True) -> LabSession:
    s = db.scalar(select(LabSession).where(LabSession.id == sid, LabSession.user_id == user.id))
    if not s:
        raise HTTPException(404, "الجلسة دي مش موجودة.")
    if active and (s.ended_at or s.expires_at <= now()):
        raise HTTPException(410, "بيئة المعمل انتهت. ابدأ واحدة جديدة.")
    return s


@router.get("")
def list_labs(user: User = Depends(current_user), db: Session = Depends(get_db)):
    sessions: dict[str, list[LabSession]] = {}
    for s in db.scalars(select(LabSession).where(LabSession.user_id == user.id)):
        sessions.setdefault(s.lab_slug, []).append(s)
    out = []
    for l in db.scalars(select(Lab).join(Track).order_by(Track.order, Lab.order)):
        mine = sessions.get(l.slug, [])
        out.append({"slug": l.slug, "title": l.title, "area": l.area, "difficulty": l.difficulty, "minutes": l.minutes, "tasks": len(l.tasks),
                    "track": {"slug": l.track.slug, "title": l.track.title}, "passed": any(s.passed_at for s in mine), "tries": len(mine)})
    return {"enabled": settings().labs_enabled, "labs": out}


@router.get("/{slug}")
def get_lab(slug: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    l = by_slug(db, Lab, slug)
    mine = list(db.scalars(select(LabSession).where(LabSession.user_id == user.id, LabSession.lab_slug == slug).order_by(LabSession.started_at.desc())))
    latest = mine[0] if mine else None
    shown = latest.hints if latest else {}
    passed = any(s.passed_at for s in mine)
    return {"slug": l.slug, "title": l.title, "area": l.area, "difficulty": l.difficulty, "minutes": l.minutes, "scenario": l.scenario,
            "tasks": [{"id": t["id"], "title": t["title"], "hint_count": len(t.get("hints", [])), "hints": t.get("hints", [])[:shown.get(t["id"], 0)]} for t in l.tasks],
            "track": {"slug": l.track.slug, "title": l.track.title}, "enabled": settings().labs_enabled, "passed": passed,
            "debrief": l.debrief if passed else None, "session": session_out(latest) if latest else None,
            "history": [session_out(s) for s in mine[:10]]}


def _boot(lab: Lab, sid: str) -> None:
    runner("POST", "/sessions", {"id": sid, "setup": lab.setup, "ttl_seconds": settings().lab_ttl_minutes * 60})


@router.post("/{slug}/start", status_code=201)
def start(slug: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    lab = by_slug(db, Lab, slug)
    for old in db.scalars(select(LabSession).where(LabSession.user_id == user.id, LabSession.ended_at.is_(None))):
        try:
            runner("DELETE", f"/sessions/{old.id}")
        except HTTPException as e:
            if e.status_code != 410:
                raise
        old.ended_at = now()
    s = LabSession(id=uuid.uuid4().hex, user_id=user.id, lab_slug=slug, started_at=now(),
                   expires_at=now() + timedelta(minutes=settings().lab_ttl_minutes), results=[], checks=0, hints={})
    _boot(lab, s.id)
    db.add(s)
    db.commit()
    return session_out(s)


@router.post("/sessions/{sid}/ticket")
def ticket(sid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return {"ticket": lab_ticket(_own(db, user, sid).id)}


@router.post("/sessions/{sid}/check")
def check(sid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own(db, user, sid)
    lab = by_slug(db, Lab, s.lab_slug)
    reported = {r["id"]: r for r in runner("POST", f"/sessions/{sid}/check", {"script": lab.check})["results"]}
    # A task the script did not report counts as failed, never as passed.
    s.results = [{"id": t["id"], "ok": bool(reported.get(t["id"], {}).get("ok")),
                  "message": str(reported.get(t["id"], {}).get("message", "الفحص مرجّعش نتيجة للمهمة دي."))[:600]} for t in lab.tasks]
    s.checks += 1
    if s.results and all(r["ok"] for r in s.results):
        s.passed_at = s.passed_at or now()
    db.commit()
    return {**session_out(s), "debrief": lab.debrief if s.passed_at else None}


@router.post("/sessions/{sid}/reset")
def reset(sid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own(db, user, sid)
    lab = by_slug(db, Lab, s.lab_slug)
    runner("DELETE", f"/sessions/{sid}")
    _boot(lab, sid)
    s.results, s.expires_at = [], now() + timedelta(minutes=settings().lab_ttl_minutes)
    db.commit()
    return session_out(s)


@router.post("/sessions/{sid}/hint/{task}")
def hint(sid: str, task: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own(db, user, sid)
    t = next((t for t in by_slug(db, Lab, s.lab_slug).tasks if t["id"] == task), None)
    if not t:
        raise HTTPException(404, "المهمة دي مش موجودة.")
    n = min(s.hints.get(task, 0) + 1, len(t.get("hints", [])))
    s.hints = {**s.hints, task: n}
    db.commit()
    return {"hints": t.get("hints", [])[:n]}


@router.post("/sessions/{sid}/stop", status_code=204)
def stop(sid: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    s = _own(db, user, sid)
    try:
        runner("DELETE", f"/sessions/{sid}")
    except HTTPException as e:
        if e.status_code != 410:
            raise
    s.ended_at = now()
    db.commit()
