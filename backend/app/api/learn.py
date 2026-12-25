"""Reading, answering, time tracking, flashcards and projects."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from .. import mastery
from ..db import get_db
from ..grading import PASS, grade, public, solution
from ..models import (Attempt, CardState, Course, Exam, Flashcard, Lab, Lesson, LessonProgress, Module, Project,
                      ProjectProgress, Question, StudyDay, Track, User, now)
from ..security import current_user

router = APIRouter(prefix="/api", tags=["learning"])


def by_slug(db: Session, model, slug: str):
    row = db.scalar(select(model).where(model.slug == slug))
    if not row:
        raise HTTPException(404, "العنصر ده مش موجود.")
    return row


def progress_for(db: Session, user: User, slug: str) -> LessonProgress:
    p = db.scalar(select(LessonProgress).where(LessonProgress.user_id == user.id, LessonProgress.lesson_slug == slug))
    if not p:
        p = LessonProgress(user_id=user.id, lesson_slug=slug)
        db.add(p)
        db.flush()
    return p


@router.get("/tracks")
def tracks(user: User = Depends(current_user), db: Session = Depends(get_db)):
    prog = {p.lesson_slug: p for p in db.scalars(select(LessonProgress).where(LessonProgress.user_id == user.id))}
    skills: dict[str, list] = {}
    for m in mastery.compute(db, user.id):
        skills.setdefault(m["track"], []).append(m)
    labs = dict(db.execute(select(Lab.track_id, func.count()).group_by(Lab.track_id)).all())
    opts = selectinload(Track.courses).selectinload(Course.modules).selectinload(Module.lessons)
    out = []
    for t in db.scalars(select(Track).options(opts).order_by(Track.order)):
        courses, ready, done = [], 0, 0
        for c in t.courses:
            modules = []
            for m in c.modules:
                lessons = []
                for l in m.lessons:
                    p = prog.get(l.slug)
                    ready += l.status == "published"
                    done += bool(p and p.completed_at)
                    lessons.append({"slug": l.slug, "title": l.title, "chapter": l.chapter, "summary": l.summary, "minutes": l.minutes,
                                    "status": l.status, "opened": bool(p), "completed": bool(p and p.completed_at)})
                modules.append({"slug": m.slug, "title": m.title, "summary": m.summary, "lessons": lessons})
            courses.append({"slug": c.slug, "title": c.title, "summary": c.summary, "level": c.level, "modules": modules})
        sk = skills.get(t.slug, [])
        weight = {"unseen": 0, "learning": .25, "proficient": .7, "mastered": 1}
        out.append({"slug": t.slug, "title": t.title, "title_en": t.title_en, "summary": t.summary, "why": t.why, "prereqs": t.prereqs,
                    "courses": courses, "lessons_ready": ready, "lessons_done": done, "labs": labs.get(t.id, 0), "skills": sk,
                    "mastery": round(sum(weight[s["level"]] for s in sk) / len(sk), 3) if sk else 0})
    return out


@router.get("/lessons/{slug}")
def lesson(slug: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    l = by_slug(db, Lesson, slug)
    course = l.module.course
    flat = list(db.execute(select(Lesson.slug, Lesson.title).join(Module).where(Module.course_id == course.id, Lesson.status == "published")
                           .order_by(Module.order, Lesson.order)))
    i = next((n for n, r in enumerate(flat) if r.slug == slug), None)
    near = lambda n: {"slug": flat[n].slug, "title": flat[n].title} if i is not None and 0 <= n < len(flat) else None
    questions = list(db.scalars(select(Question).where(Question.lesson_slug == slug).order_by(Question.order)))
    best = dict(db.execute(select(Attempt.question_slug, func.max(Attempt.score)).where(
        Attempt.user_id == user.id, Attempt.question_slug.in_([q.slug for q in questions])).group_by(Attempt.question_slug)).all())
    labs = db.scalars(select(Lab).where(Lab.track_id == course.track_id).order_by(Lab.order))
    p = progress_for(db, user, slug) if l.status == "published" else None
    db.commit()
    return {"slug": l.slug, "title": l.title, "chapter": l.chapter, "summary": l.summary, "minutes": l.minutes, "status": l.status,
            "blocks": l.blocks, "references": l.references, "concepts": l.concepts,
            "track": {"slug": course.track.slug, "title": course.track.title}, "course": {"slug": course.slug, "title": course.title},
            "module": {"slug": l.module.slug, "title": l.module.title},
            "prev": near(i - 1) if i is not None else None, "next": near(i + 1) if i is not None else None,
            "questions": [{**public(q), "best": best.get(q.slug)} for q in questions],
            "labs": [{"slug": x.slug, "title": x.title, "minutes": x.minutes} for x in labs if set(x.concepts) & set(l.concepts)],
            "progress": {"seconds": p.seconds, "completed_at": p.completed_at, "notes": p.notes} if p else None}


class Answer(BaseModel):
    value: str | int | bool | list[int | str] | None = None


@router.post("/questions/{slug}/answer")
def answer(slug: str, body: Answer, source: str = "lesson", user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = by_slug(db, Question, slug)
    # Block using the practice endpoint to peek at answers during a running exam.
    open_exams = db.scalars(select(Exam).where(Exam.user_id == user.id, Exam.submitted_at.is_(None)))
    if e := next((e for e in open_exams if slug in e.question_slugs and (e.deadline is None or e.deadline > now())), None):
        raise HTTPException(409, f"السؤال ده في امتحان مفتوح ({e.title}). سلّمه من صفحة الامتحانات وارجع هنا.")
    if body.value in (None, "", []):
        raise HTTPException(422, "اكتب أو اختار إجابة الأول.")
    if isinstance(body.value, str) and len(body.value) > 4000:
        raise HTTPException(422, "الإجابة أطول من المسموح.")
    score, notes = grade(q, body.model_dump())
    db.add(Attempt(user_id=user.id, question_slug=slug, concepts=q.concepts, score=score, response=body.model_dump(),
                   source="review" if source == "review" else "lesson"))
    db.commit()
    return {"score": score, "passed": score >= PASS, "notes": notes, **solution(q)}


@router.post("/lessons/{slug}/complete")
def complete(slug: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    l = by_slug(db, Lesson, slug)
    if l.status != "published":
        raise HTTPException(409, "الدرس ده لسه متكتبش.")
    need = set(db.scalars(select(Question.slug).where(Question.lesson_slug == slug)))
    ok = set(db.scalars(select(Attempt.question_slug).where(Attempt.user_id == user.id, Attempt.question_slug.in_(need), Attempt.score >= PASS)))
    if need - ok:
        raise HTTPException(409, f"لسه {len(need - ok)} سؤال محتاج تجاوبه صح قبل ما الدرس يتقفل.")
    p = progress_for(db, user, slug)
    p.completed_at = p.completed_at or now()
    db.commit()
    return {"completed_at": p.completed_at}


class Notes(BaseModel):
    notes: str = Field(max_length=20000)


@router.put("/lessons/{slug}/notes", status_code=204)
def save_notes(slug: str, body: Notes, user: User = Depends(current_user), db: Session = Depends(get_db)):
    by_slug(db, Lesson, slug)
    progress_for(db, user, slug).notes = body.notes
    db.commit()


class Ping(BaseModel):
    lesson: str | None = None


@router.post("/study/ping", status_code=204)
def ping(body: Ping, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Called every 30 s while the tab is visible. Credit is the real gap since the last ping, capped at 45 s."""
    t = now()
    last = db.scalar(select(func.max(StudyDay.last_ping_at)).where(StudyDay.user_id == user.id))
    gap = (t - last).total_seconds() if last else 30
    credit = int(gap) if gap <= 45 else 30
    day = db.scalar(select(StudyDay).where(StudyDay.user_id == user.id, StudyDay.day == t.date()))
    if not day:
        day = StudyDay(user_id=user.id, day=t.date(), seconds=0)
        db.add(day)
    day.seconds += credit
    day.last_ping_at = t
    if body.lesson and db.scalar(select(Lesson.id).where(Lesson.slug == body.lesson)):
        p = progress_for(db, user, body.lesson)
        p.seconds += credit
        p.last_seen_at = t
    db.commit()


# ---------- flashcards (SM-2) ----------
@router.get("/cards")
def cards(track: str | None = None, limit: int = 30, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = select(Flashcard, CardState, Track.slug).join(Track, Track.id == Flashcard.track_id).outerjoin(
        CardState, (CardState.card_slug == Flashcard.slug) & (CardState.user_id == user.id))
    if track:
        q = q.where(Track.slug == track)
    due, new, later = [], [], 0
    for c, s, ts in db.execute(q.order_by(Track.order, Flashcard.order)):
        item = {"slug": c.slug, "front": c.front, "back": c.back, "track": ts, "new": s is None, "interval": s.interval_days if s else 0}
        if s is None:
            new.append(item)
        elif s.due_at <= now():
            due.append((s.due_at, item))
        else:
            later += 1
    ordered = [i for _, i in sorted(due, key=lambda x: x[0])] + new[:10]
    return {"cards": ordered[:max(1, min(limit, 100))], "due": len(due), "new": len(new), "scheduled": later}


class Review(BaseModel):
    grade: int = Field(ge=0, le=3)  # 0 again, 1 hard, 2 good, 3 easy


def schedule(s: CardState, g: int) -> None:
    quality = (1, 3, 4, 5)[g]
    if quality < 3:
        s.reps, s.interval_days, s.lapses = 0, 0, s.lapses + 1
    else:
        s.reps += 1
        s.interval_days = 1 if s.reps == 1 else 4 if s.reps == 2 else max(s.interval_days + 1, round(s.interval_days * s.ease))
        if g == 1:
            s.interval_days = max(1, round(s.interval_days * .6))
    s.ease = max(1.3, s.ease + .1 - (5 - quality) * (.08 + (5 - quality) * .02))
    s.last_at = now()
    s.due_at = s.last_at + (timedelta(days=s.interval_days) if s.interval_days else timedelta(minutes=10))


@router.post("/cards/{slug}/review")
def review(slug: str, body: Review, user: User = Depends(current_user), db: Session = Depends(get_db)):
    by_slug(db, Flashcard, slug)
    s = db.scalar(select(CardState).where(CardState.user_id == user.id, CardState.card_slug == slug))
    if not s:
        s = CardState(user_id=user.id, card_slug=slug, ease=2.5, interval_days=0, reps=0, lapses=0)
        db.add(s)
    schedule(s, body.grade)
    db.commit()
    return {"due_at": s.due_at, "interval_days": s.interval_days}


# ---------- projects ----------
def project_out(p: Project, s: ProjectProgress | None) -> dict:
    return {"slug": p.slug, "title": p.title, "brief": p.brief, "requirements": p.requirements, "milestones": p.milestones, "rubric": p.rubric,
            "track": {"slug": p.track.slug, "title": p.track.title}, "progress": s.milestones if s else {}, "self_review": s.rubric if s else {}}


@router.get("/projects")
def projects(user: User = Depends(current_user), db: Session = Depends(get_db)):
    st = {s.project_slug: s for s in db.scalars(select(ProjectProgress).where(ProjectProgress.user_id == user.id))}
    return [project_out(p, st.get(p.slug)) for p in db.scalars(select(Project).join(Track).order_by(Track.order, Project.order))]


class Milestone(BaseModel):
    done: bool
    evidence: str = Field("", max_length=500)
    notes: str = Field("", max_length=8000)


def project_state(db: Session, user: User, slug: str) -> ProjectProgress:
    s = db.scalar(select(ProjectProgress).where(ProjectProgress.user_id == user.id, ProjectProgress.project_slug == slug))
    if not s:
        s = ProjectProgress(user_id=user.id, project_slug=slug, milestones={}, rubric={})
        db.add(s)
    return s


@router.put("/projects/{slug}/milestones/{mid}")
def set_milestone(slug: str, mid: str, body: Milestone, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = by_slug(db, Project, slug)
    if mid not in {m["id"] for m in p.milestones}:
        raise HTTPException(404, "المرحلة دي مش في المشروع.")
    if body.done and len(body.evidence.strip()) < 8:
        raise HTTPException(422, "عشان تقفل المرحلة، حط دليل: لينك commit أو PR أو ناتج أمر.")
    s = project_state(db, user, slug)
    s.milestones = {**s.milestones, mid: {**body.model_dump(), "at": now().isoformat()}}
    s.updated_at = now()
    db.commit()
    return project_out(p, s)


class SelfReview(BaseModel):
    scores: dict[str, int]


@router.put("/projects/{slug}/review")
def self_review(slug: str, body: SelfReview, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = by_slug(db, Project, slug)
    s = project_state(db, user, slug)
    ids = {r["id"] for r in p.rubric}
    s.rubric = {k: max(0, min(3, v)) for k, v in body.scores.items() if k in ids}
    db.commit()
    return project_out(p, s)
