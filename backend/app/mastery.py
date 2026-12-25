"""Skill mastery from evidence only. Opening a lesson contributes nothing."""
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Attempt, Concept, Lab, LabSession, Track

LEVELS = ("unseen", "learning", "proficient", "mastered")
MIN_ATTEMPTS = 3


def level_for(score: float, questions: int, lab_exists: bool, lab_passed: bool) -> str:
    if questions == 0 and not lab_passed:
        return "unseen"
    if score >= 0.85 and questions >= MIN_ATTEMPTS and (lab_passed or not lab_exists):
        return "mastered"
    if (score >= 0.7 and questions >= 2) or (lab_passed and (questions == 0 or score >= 0.7)):
        return "proficient"
    return "learning"


def compute(db: Session, user_id: int) -> list[dict]:
    history: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for a in db.scalars(select(Attempt).where(Attempt.user_id == user_id).order_by(Attempt.at)):
        for c in a.concepts:
            history[c][a.question_slug].append(a.score)

    passed = set(db.scalars(select(LabSession.lab_slug).where(LabSession.user_id == user_id, LabSession.passed_at.is_not(None))))
    lab_concepts, passed_concepts = set(), set()
    for lab in db.scalars(select(Lab)):
        lab_concepts.update(lab.concepts)
        if lab.slug in passed:
            passed_concepts.update(lab.concepts)

    out = []
    rows = db.execute(select(Concept, Track.slug, Track.title).join(Track).order_by(Track.order, Concept.order))
    for concept, track_slug, track_title in rows:
        per_q = history.get(concept.slug, {})
        # Latest answer counts double the average of earlier ones: improvement shows, one lucky retry doesn't erase history.
        scores = [s[-1] if len(s) == 1 else (2 * s[-1] + sum(s[:-1]) / len(s[:-1])) / 3 for s in per_q.values()]
        score = sum(scores) / len(scores) if scores else 0.0
        has_lab, lab_ok = concept.slug in lab_concepts, concept.slug in passed_concepts
        out.append({"slug": concept.slug, "title": concept.title, "track": track_slug, "track_title": track_title,
                    "score": round(score, 3), "questions": len(per_q), "attempts": sum(map(len, per_q.values())),
                    "lab_required": has_lab, "lab_passed": lab_ok,
                    "level": level_for(score, len(per_q), has_lab, lab_ok)})
    return out
