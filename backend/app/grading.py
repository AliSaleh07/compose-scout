"""Automatic grading. Every function is pure: (question, response) -> (score 0..1, notes)."""
import re

TYPES = {"mcq", "multi", "truefalse", "short", "predict", "config", "troubleshoot"}
PASS = 0.7


def normalise(text: str) -> str:
    text = re.sub(r"[\u064b-\u0652]", "", str(text).lower())        # Arabic diacritics
    text = re.sub(r"[أإآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"\s+", " ", text).strip().strip(".؟!،")


def _set_score(chosen: set, right: set) -> float:
    """Partial credit, and each wrong pick cancels a right one so 'select all' earns nothing extra."""
    return max(0.0, (len(chosen & right) - len(chosen - right)) / len(right)) if right else 0.0


def grade(q, response: dict) -> tuple[float, list[str]]:
    a, value = q.answer, (response or {}).get("value")
    if value in (None, "", []):
        return 0.0, ["مفيش إجابة."]
    if q.type in ("mcq", "troubleshoot", "truefalse"):
        return (1.0 if value == a["value"] else 0.0), []
    if q.type in ("multi", "config"):
        if not isinstance(value, list):
            return 0.0, ["شكل الإجابة غير صالح."]
        chosen, right = set(value), set(a["value"])
        notes = []
        if right - chosen:
            notes.append(f"فاتك {len(right - chosen)} من الاختيارات الصح.")
        if chosen - right:
            notes.append(f"اخترت {len(chosen - right)} زيادة مش صح.")
        return _set_score(chosen, right), notes
    if q.type == "predict":
        return (1.0 if normalise(value) in {normalise(x) for x in a["accept"]} else 0.0), []
    if q.type == "short":
        text, points = normalise(value), a["points"]
        missed = [p["label"] for p in points if not any(normalise(w) in text for w in p["any"])]
        return (len(points) - len(missed)) / len(points), [f"النقطة دي مش ظاهرة في إجابتك: {m}" for m in missed]
    return 0.0, ["نوع السؤال مش مدعوم."]


def public(q) -> dict:
    """What a learner may see before answering: never the answer, explanation or misconception."""
    return {"slug": q.slug, "type": q.type, "difficulty": q.difficulty, "prompt": q.prompt, "code": q.code,
            "options": q.options, "concepts": q.concepts, "track": q.track.slug}


def solution(q) -> dict:
    return {"answer": q.answer, "explanation": q.explanation, "misconception": q.misconception, "criteria": q.criteria}
