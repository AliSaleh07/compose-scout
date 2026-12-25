import random
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..grading import PASS, grade, public, solution
from ..models import Attempt, Course, Exam, Lab, LabSession, Lesson, Module, Question, Track, User, now
from ..security import current_user
from .learn import by_slug

router = APIRouter(prefix="/api/exams", tags=["exams"])
GRACE = timedelta(seconds=20)  # network delay on auto-submit


class NewExam(BaseModel):
    kind: str = Field(pattern="^(diagnostic|random|topic|module|practical)$")
    track: str | None = None
    concept: str | None = None
    module: str | None = None
    count: int = Field(10, ge=1, le=50)
    minutes: int | None = Field(None, ge=1, le=240)


def _pick(db: Session, b: NewExam) -> tuple[str, list[str], list[str]]:
    q = select(Question).join(Track)
    if b.kind == "practical":
        labs = select(Lab).join(Track)
        if b.track:
            labs = labs.where(Track.slug == b.track)
        pool = [l.slug for l in db.scalars(labs)]
        if not pool:
            raise HTTPException(409, "مفيش معامل في الاختيار ده لسه.")
        return "امتحان عملي", [], random.sample(pool, min(b.count, 3, len(pool)))
    if b.kind == "module":
        m = by_slug(db, Module, b.module or "")
        lessons = [l.slug for l in m.lessons]
        pool = [x.slug for x in db.scalars(q.where(Question.lesson_slug.in_(lessons)))]
        title = f"الامتحان النهائي: {m.title}"
        b.count = max(b.count, 12)
    elif b.kind == "topic":
        if b.concept:
            pool = [x.slug for x in db.scalars(q.where(Question.concepts.contains([b.concept])))]
        else:
            pool = [x.slug for x in db.scalars(q.where(Track.slug == by_slug(db, Track, b.track or "").slug))]
        title = "امتحان موضوع"
    elif b.kind == "diagnostic":
        # Even spread: two questions per track, different concepts where possible.
        groups: dict[int, list] = {}
        for x in db.scalars(q):
            groups.setdefault(x.track_id, []).append(x)
        chosen = []
        for items in groups.values():
            random.shuffle(items)
            first = items[0]
            second = next((i for i in items[1:] if set(i.concepts) != set(first.concepts)), items[1] if len(items) > 1 else None)
            chosen += [first.slug] + ([second.slug] if second else [])
        return "تحديد المستوى", chosen, []
    else:
        pool, title = [x.slug for x in db.scalars(q)], "امتحان عشوائي"
    if not pool:
        raise HTTPException(409, "مفيش أسئلة في الاختيار ده لسه.")
    return title, random.sample(pool, min(b.count, len(pool))), []


def _finish(db: Session, e: Exam) -> None:
    if e.submitted_at:
        return
    end = now()
    if e.deadline:
        end = min(end, e.deadline + GRACE)
    questions = {q.slug: q for q in db.scalars(select(Question).where(Question.slug.in_(e.question_slugs)))}
    results, scores = {}, []
    for slug in e.question_slugs:
        q = questions.get(slug)
        if not q:
            continue
        resp = e.responses.get(slug) or {}
        score, notes = grade(q, resp)
        results[slug] = {"score": score, "notes": notes}
        scores.append(score)
        db.add(Attempt(user_id=e.user_id, question_slug=slug, concepts=q.concepts, score=score, response=resp, source="exam", exam_id=e.id, at=end))
    for slug in e.lab_slugs:
        # Practical evidence only counts when the lab was started and passed inside the exam window.
        ok = db.scalar(select(LabSession.id).where(LabSession.user_id == e.user_id, LabSession.lab_slug == slug,
                                                   LabSession.started_at >= e.started_at, LabSession.passed_at <= end))
        best = max((sum(r["ok"] for r in s.results) / len(s.results) for s in db.scalars(select(LabSession).where(
            LabSession.user_id == e.user_id, LabSession.lab_slug == slug, LabSession.started_at >= e.started_at,
            LabSession.started_at <= end)) if s.results), default=0.0)
        score = 1.0 if ok else best
        results[slug] = {"score": score, "notes": []}
        scores.append(score)
    e.results, e.submitted_at = results, end
    e.score = round(sum(scores) / len(scores), 4) if scores else 0.0


def _summary(e: Exam) -> dict:
    return {"id": e.id, "kind": e.kind, "title": e.title, "started_at": e.started_at, "deadline": e.deadline, "submitted_at": e.submitted_at,
            "score": e.score, "passed": e.score is not None and e.score >= PASS, "questions": len(e.question_slugs), "labs": len(e.lab_slugs)}


def _view(db: Session, e: Exam) -> dict:
    qs = {q.slug: q for q in db.scalars(select(Question).where(Question.slug.in_(e.question_slugs)))}
    labs = {l.slug: l for l in db.scalars(select(Lab).where(Lab.slug.in_(e.lab_slugs)))}
    items = []
    for s in e.question_slugs:
        if s in qs:
            item = {**public(qs[s]), "response": e.responses.get(s)}
            if e.submitted_at:
                item |= {"result": e.results.get(s), **solution(qs[s])}
            items.append(item)
    return {**_summary(e), "server_time": now(), "items": items,
            "practical": [{"slug": s, "title": labs[s].title, "minutes": labs[s].minutes, "result": e.results.get(s)} for s in e.lab_slugs if s in labs]}


def _own(db: Session, user: User, eid: int) -> Exam:
    e = db.scalar(select(Exam).where(Exam.id == eid, Exam.user_id == user.id).with_for_update())
    if not e:
        raise HTTPException(404, "الامتحان ده مش موجود.")
    if not e.submitted_at and e.deadline and now() > e.deadline + GRACE:
        _finish(db, e)
        db.commit()
    return e


@router.get("")
def list_exams(user: User = Depends(current_user), db: Session = Depends(get_db)):
    ids = list(db.scalars(select(Exam.id).where(Exam.user_id == user.id).order_by(Exam.started_at.desc()).limit(50)))
    return [_summary(_own(db, user, i)) for i in ids]


@router.get("/options")
def options(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Modules that have enough questions for a final exam."""
    rows = db.execute(select(Module.slug, Module.title, Track.title.label("track"), Lesson.slug.label("lesson")).join(Lesson, Lesson.module_id == Module.id)
                      .join(Course, Course.id == Module.course_id).join(Track, Track.id == Course.track_id).order_by(Track.order, Module.order))
    has = {}
    for s in db.scalars(select(Question.lesson_slug).where(Question.lesson_slug.is_not(None))):
        has[s] = has.get(s, 0) + 1
    mods: dict[str, dict] = {}
    for r in rows:
        m = mods.setdefault(r.slug, {"slug": r.slug, "title": r.title, "track": r.track, "questions": 0})
        m["questions"] += has.get(r.lesson, 0)
    return [m for m in mods.values() if m["questions"] >= 6]


@router.post("", status_code=201)
def create(body: NewExam, user: User = Depends(current_user), db: Session = Depends(get_db)):
    title, questions, labs = _pick(db, body)
    t = now()
    e = Exam(user_id=user.id, kind=body.kind, title=title, scope=body.model_dump(), question_slugs=questions, lab_slugs=labs,
             responses={}, results={}, started_at=t, deadline=t + timedelta(minutes=body.minutes) if body.minutes else None)
    db.add(e)
    db.commit()
    return _view(db, e)


@router.get("/{eid}")
def get_exam(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _view(db, _own(db, user, eid))


class Save(BaseModel):
    slug: str
    value: str | int | bool | list[int | str] | None = None


@router.put("/{eid}/answer", status_code=204)
def save(eid: int, body: Save, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e = _own(db, user, eid)
    if e.submitted_at:
        raise HTTPException(409, "الامتحان اتسلّم خلاص.")
    if body.slug not in e.question_slugs:
        raise HTTPException(404, "السؤال ده مش في الامتحان.")
    if isinstance(body.value, str) and len(body.value) > 4000:
        raise HTTPException(422, "الإجابة أطول من المسموح.")
    e.responses = {**e.responses, body.slug: {"value": body.value}}
    db.commit()


@router.post("/{eid}/submit")
def submit(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e = _own(db, user, eid)
    _finish(db, e)
    db.commit()
    return _view(db, e)
