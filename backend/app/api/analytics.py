from collections import Counter
from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import mastery
from ..db import get_db
from ..grading import PASS
from ..models import (Attempt, CardState, Course, Exam, Lab, LabSession, Lesson, LessonProgress, Module, Question, StudyDay, Track,
                      User, now)
from ..security import current_user

router = APIRouter(prefix="/api", tags=["analytics"])


def repeated_mistakes(db: Session, uid: int) -> list[dict]:
    """Questions missed twice or more whose latest answer is still wrong."""
    hist: dict[str, list] = {}
    for a in db.scalars(select(Attempt).where(Attempt.user_id == uid).order_by(Attempt.at)):
        hist.setdefault(a.question_slug, []).append(a)
    hot = {s: h for s, h in hist.items() if sum(x.score < PASS for x in h) >= 2 and h[-1].score < PASS}
    qs = {q.slug: q for q in db.scalars(select(Question).where(Question.slug.in_(hot)))}
    out = [{"slug": s, "prompt": qs[s].prompt, "misses": sum(x.score < PASS for x in h), "concepts": qs[s].concepts,
            "lesson": qs[s].lesson_slug, "last": h[-1].at} for s, h in hot.items() if s in qs]
    return sorted(out, key=lambda x: -x["misses"])[:10]


def next_lesson(db: Session, uid: int) -> dict | None:
    """Continue the lesson in progress, else the first open one in the first track whose prerequisites have been started."""
    prog = {p.lesson_slug: p for p in db.scalars(select(LessonProgress).where(LessonProgress.user_id == uid))}
    rows = list(db.execute(select(Lesson, Course.title, Track.slug, Track.title).join(Module, Module.id == Lesson.module_id)
                           .join(Course, Course.id == Module.course_id).join(Track, Track.id == Course.track_id)
                           .where(Lesson.status == "published").order_by(Track.order, Course.order, Module.order, Lesson.order)))
    out = lambda r, why: {"slug": r[0].slug, "title": r[0].title, "summary": r[0].summary, "minutes": r[0].minutes, "course": r[1], "track": r[3], "reason": why}
    started = [r for r in rows if (p := prog.get(r[0].slug)) and not p.completed_at and p.seconds >= 30]
    if started:
        return out(max(started, key=lambda r: prog[r[0].slug].last_seen_at), "resume")
    levels = {m["slug"]: m["level"] for m in mastery.compute(db, uid)}
    for r in rows:
        p = prog.get(r[0].slug)
        known = r[0].concepts and all(levels.get(c) in ("proficient", "mastered") for c in r[0].concepts)
        if not (p and p.completed_at) and not known:
            return out(r, "next")
    return None


@router.get("/dashboard")
def dashboard(user: User = Depends(current_user), db: Session = Depends(get_db)):
    skills = mastery.compute(db, user.id)
    today = now().date()
    days = dict(db.execute(select(StudyDay.day, StudyDay.seconds).where(StudyDay.user_id == user.id, StudyDay.day > today - timedelta(days=84))).all())
    streak, d = 0, today if days.get(today, 0) >= 300 else today - timedelta(days=1)
    while days.get(d, 0) >= 300:  # a study day is five minutes or more
        streak, d = streak + 1, d - timedelta(days=1)
    due = db.scalar(select(func.count()).select_from(CardState).where(CardState.user_id == user.id, CardState.due_at <= now()))
    weak = sorted((s for s in skills if s["questions"] and s["score"] < PASS), key=lambda s: s["score"])
    lab_gap = [s for s in skills if s["lab_required"] and not s["lab_passed"] and s["score"] >= PASS and s["questions"] >= 2]
    labs = list(db.scalars(select(Lab)))
    recs = []
    if due:
        recs.append({"kind": "cards", "title": f"راجع {due} بطاقة مستحقة", "why": "ميعاد مراجعتها جه، والتأخير بيزوّد النسيان.", "to": "/flashcards"})
    for w in weak[:2]:
        recs.append({"kind": "weak", "title": f"امتحان قصير على: {w['title']}", "why": f"درجتك فيه {round(w['score'] * 100)}% في {w['questions']} سؤال.", "to": f"/exams?concept={w['slug']}"})
    for g in lab_gap[:2]:
        lab = next((l for l in labs if g["slug"] in l.concepts), None)
        if lab:
            recs.append({"kind": "lab", "title": f"أثبت {g['title']} عمليًا", "why": "إجاباتك النظرية كويسة، وناقصك معمل ناجح.", "to": f"/labs/{lab.slug}"})
    return {"next": next_lesson(db, user.id), "recommendations": recs, "streak": streak, "today_seconds": days.get(today, 0),
            "daily_minutes": int(user.settings.get("daily_minutes", 45)),
            "days": [{"day": today - timedelta(days=i), "seconds": days.get(today - timedelta(days=i), 0)} for i in range(83, -1, -1)],
            "levels": Counter(s["level"] for s in skills), "skills_total": len(skills),
            "diagnosed": bool(db.scalar(select(Exam.id).where(Exam.user_id == user.id, Exam.kind == "diagnostic", Exam.submitted_at.is_not(None)).limit(1)))}


@router.get("/analytics")
def analytics(user: User = Depends(current_user), db: Session = Depends(get_db)):
    uid = user.id
    skills = mastery.compute(db, uid)
    exams = [{"id": e.id, "title": e.title, "score": e.score, "at": e.submitted_at} for e in db.scalars(
        select(Exam).where(Exam.user_id == uid, Exam.submitted_at.is_not(None)).order_by(Exam.submitted_at))]
    count = lambda *w: db.scalar(select(func.count()).where(*w))
    return {
        "totals": {
            "seconds": db.scalar(select(func.coalesce(func.sum(StudyDay.seconds), 0)).where(StudyDay.user_id == uid)),
            "lessons_done": count(LessonProgress.user_id == uid, LessonProgress.completed_at.is_not(None)),
            "lessons_ready": count(Lesson.status == "published"),
            "answers": count(Attempt.user_id == uid),
            "accuracy": db.scalar(select(func.avg(Attempt.score)).where(Attempt.user_id == uid)),
            "labs_passed": db.scalar(select(func.count(func.distinct(LabSession.lab_slug))).where(LabSession.user_id == uid, LabSession.passed_at.is_not(None))),
            "labs_total": count(Lab.id > 0)},
        "skills": skills, "exams": exams, "mistakes": repeated_mistakes(db, uid),
        "weak": sorted((s for s in skills if s["questions"] and s["score"] < PASS), key=lambda s: s["score"])[:8]}


@router.get("/history")
def history(limit: int = 100, user: User = Depends(current_user), db: Session = Depends(get_db)):
    uid, items = user.id, []
    titles = dict(db.execute(select(Lesson.slug, Lesson.title)).all())
    labs = dict(db.execute(select(Lab.slug, Lab.title)).all())
    for p in db.scalars(select(LessonProgress).where(LessonProgress.user_id == uid)):
        t = titles.get(p.lesson_slug, p.lesson_slug)
        items.append({"kind": "opened", "title": t, "at": p.opened_at, "to": f"/lessons/{p.lesson_slug}"})
        if p.completed_at:
            items.append({"kind": "completed", "title": t, "at": p.completed_at, "to": f"/lessons/{p.lesson_slug}"})
    for e in db.scalars(select(Exam).where(Exam.user_id == uid, Exam.submitted_at.is_not(None))):
        items.append({"kind": "exam", "title": e.title, "at": e.submitted_at, "score": e.score, "to": f"/exams/{e.id}"})
    for s in db.scalars(select(LabSession).where(LabSession.user_id == uid)):
        items.append({"kind": "lab_passed" if s.passed_at else "lab", "title": labs.get(s.lab_slug, s.lab_slug), "at": s.passed_at or s.started_at, "to": f"/labs/{s.lab_slug}"})
    return sorted(items, key=lambda i: i["at"], reverse=True)[:max(1, min(limit, 300))]
