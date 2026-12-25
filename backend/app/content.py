"""One content format for everything: YAML files on disk, the admin editor, and import/export.

A bundle is {entity: [rows]}. Rows point at their parent by slug, never by database id.
"""
from pathlib import Path
from typing import Annotated, Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Concept, Course, Flashcard, Lab, Lesson, Module, Project, Question, Track, now

Slug = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{1,118}$")]


class Row(BaseModel):
    model_config = ConfigDict(extra="forbid")
    slug: Slug
    order: int = 0


class TrackIn(Row):
    title: str
    title_en: str = ""
    summary: str = ""
    why: str = ""
    prereqs: list[Slug] = []


class CourseIn(Row):
    track: Slug
    title: str
    summary: str = ""
    level: Literal["foundation", "intermediate", "advanced"] = "intermediate"


class ModuleIn(Row):
    course: Slug
    title: str
    summary: str = ""


class ConceptIn(Row):
    track: Slug
    title: str


# ----- lesson blocks -----
class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Md(Strict):
    type: Literal["md"]
    text: str


class Callout(Strict):
    type: Literal["callout"]
    tone: Literal["note", "warn", "security", "production"]
    title: str = ""
    text: str


class Code(Strict):
    type: Literal["code"]
    lang: str = "bash"
    title: str = ""
    code: str
    notes: list[str] = []  # line-by-line explanation


class Terminal(Strict):
    type: Literal["terminal"]
    title: str = ""
    # `out` is illustrative output; `guess` asks for a prediction before revealing it
    steps: list[dict[Literal["cmd", "out", "why", "guess"], str]]


class TableB(Strict):
    type: Literal["table"]
    title: str = ""
    head: list[str]
    rows: list[list[str]]


class Compare(Strict):
    type: Literal["compare"]
    lang: str = "bash"
    before: str
    after: str
    before_title: str = "قبل"
    after_title: str = "بعد"
    text: str = ""


class Expand(Strict):
    type: Literal["expand"]
    title: str
    text: str


class Steps(Strict):
    type: Literal["steps"]
    title: str = ""
    items: list[dict[Literal["title", "text", "code"], str]]


class Node(Strict):
    id: str
    label: str
    sub: str = ""
    detail: str = ""
    x: float
    y: float
    w: float = 150
    kind: Literal["box", "store", "actor", "boundary"] = "box"
    h: float = 56


class Edge(Strict):
    a: str
    b: str
    label: str = ""
    dashed: bool = False


class Frame(Strict):
    text: str
    nodes: list[str] = []
    edges: list[int] = []


class Diagram(Strict):
    type: Literal["diagram"]
    title: str = ""
    width: float = 720
    height: float = 320
    nodes: list[Node]
    edges: list[Edge] = []
    frames: list[Frame] = []  # step-through animation

    @model_validator(mode="after")
    def refs(self):
        ids = {n.id for n in self.nodes}
        for e in self.edges:
            if e.a not in ids or e.b not in ids:
                raise ValueError(f"diagram edge {e.a}->{e.b} points at a missing node")
        for f in self.frames:
            if set(f.nodes) - ids or any(i >= len(self.edges) for i in f.edges):
                raise ValueError("diagram frame points at a missing node or edge")
        return self


class Challenge(Strict):
    type: Literal["challenge"]
    title: str
    text: str
    hints: list[str] = []


class Image(Strict):
    type: Literal["image"]
    src: str = Field(pattern=r"^/api/assets/[A-Za-z0-9._-]+$")
    alt: str
    caption: str = ""


Block = Annotated[Md | Callout | Code | Terminal | TableB | Compare | Expand | Steps | Diagram | Challenge | Image, Field(discriminator="type")]


class Ref(Strict):
    title: str
    url: str = Field(pattern=r"^https://")


class LessonIn(Row):
    module: Slug
    title: str
    chapter: str = ""
    summary: str = ""
    minutes: int = Field(20, ge=1, le=300)
    status: Literal["planned", "published"] = "planned"
    blocks: list[Block] = []
    references: list[Ref] = []
    concepts: list[Slug] = []

    @model_validator(mode="after")
    def has_body(self):
        if self.status == "published" and not self.blocks:
            raise ValueError(f"lesson {self.slug} is published but empty")
        return self


class QuestionIn(Row):
    track: Slug
    lesson_slug: Slug | None = None
    type: Literal["mcq", "multi", "truefalse", "short", "predict", "config", "troubleshoot"]
    difficulty: int = Field(2, ge=1, le=5)
    prompt: str
    code: str = ""
    options: list[str] = []
    answer: dict[str, Any]
    explanation: str = Field(min_length=10)
    misconception: str = ""
    criteria: str = ""
    concepts: list[Slug] = Field(min_length=1)

    @model_validator(mode="after")
    def answer_shape(self):
        a, n = self.answer, len(self.options)
        bad = lambda m: ValueError(f"question {self.slug}: {m}")
        if self.type in ("mcq", "troubleshoot"):
            if type(a.get("value")) is not int or not 0 <= a["value"] < n:
                raise bad("answer.value must be the index of an option")
        elif self.type == "multi":
            v = a.get("value")
            if not isinstance(v, list) or not v or any(type(i) is not int or not 0 <= i < n for i in v):
                raise bad("answer.value must list option indexes")
        elif self.type == "config":
            v, lines = a.get("value"), len(self.code.rstrip("\n").split("\n"))
            if not isinstance(v, list) or not v or any(type(i) is not int or not 1 <= i <= lines for i in v):
                raise bad("answer.value must list 1-based line numbers of `code`")
        elif self.type == "truefalse":
            if type(a.get("value")) is not bool:
                raise bad("answer.value must be true or false")
        elif self.type == "predict":
            if not a.get("accept"):
                raise bad("answer.accept needs at least one string")
        elif self.type == "short":
            if not a.get("points") or any(not p.get("label") or not p.get("any") for p in a["points"]) or not a.get("model"):
                raise bad("answer needs points [{label, any}] and a model answer")
        return self


class FlashcardIn(Row):
    track: Slug
    front: str
    back: str
    concepts: list[Slug] = []


class LabTask(Strict):
    id: Slug
    title: str
    hints: list[str] = []


class LabIn(Row):
    track: Slug
    title: str
    area: str = ""
    difficulty: int = Field(2, ge=1, le=5)
    minutes: int = 20
    scenario: str
    tasks: list[LabTask] = Field(min_length=1)
    setup: str = Field("", max_length=60000)
    check: str = Field(min_length=10, max_length=60000)
    debrief: str = ""
    concepts: list[Slug] = Field(min_length=1)


class Mile(Strict):
    id: Slug
    title: str
    text: str
    accept: list[str] = []


class Criterion(Strict):
    id: Slug
    title: str
    text: str = ""


class ProjectIn(Row):
    track: Slug
    title: str
    brief: str
    requirements: list[str] = []
    milestones: list[Mile] = Field(min_length=1)
    rubric: list[Criterion] = []


# entity -> (schema, model, {payload field: (parent model, fk column)}); order matters for imports
ENTITIES: dict[str, tuple] = {
    "tracks": (TrackIn, Track, {}),
    "concepts": (ConceptIn, Concept, {"track": (Track, "track_id")}),
    "courses": (CourseIn, Course, {"track": (Track, "track_id")}),
    "modules": (ModuleIn, Module, {"course": (Course, "course_id")}),
    "lessons": (LessonIn, Lesson, {"module": (Module, "module_id")}),
    "labs": (LabIn, Lab, {"track": (Track, "track_id")}),
    "questions": (QuestionIn, Question, {"track": (Track, "track_id")}),
    "flashcards": (FlashcardIn, Flashcard, {"track": (Track, "track_id")}),
    "projects": (ProjectIn, Project, {"track": (Track, "track_id")}),
}


class ContentError(ValueError):
    pass


def upsert(db: Session, entity: str, raw: dict, *, edited: bool, keep_edited: bool = False):
    schema, model, parents = ENTITIES[entity]
    try:
        data = schema.model_validate(raw).model_dump()
    except ValueError as e:
        raise ContentError(f"{entity}/{raw.get('slug', '?')}: {e}") from e
    row = db.scalar(select(model).where(model.slug == data["slug"]))
    if row and keep_edited and row.edited_at:
        return row, "kept"
    for field, (parent, column) in parents.items():
        pid = db.scalar(select(parent.id).where(parent.slug == data.pop(field)))
        if pid is None:
            raise ContentError(f"{entity}/{data['slug']}: {field} '{raw.get(field)}' is not defined")
        data[column] = pid
    if data.get("concepts"):
        known = set(db.scalars(select(Concept.slug).where(Concept.slug.in_(data["concepts"]))))
        if missing := set(data["concepts"]) - known:
            raise ContentError(f"{entity}/{data['slug']}: unknown concepts {sorted(missing)}")
    if entity == "questions" and data["lesson_slug"] and not db.scalar(select(Lesson.id).where(Lesson.slug == data["lesson_slug"])):
        raise ContentError(f"questions/{data['slug']}: lesson '{data['lesson_slug']}' is not defined")
    state = "updated" if row else "created"
    if not row:
        row = model()
        db.add(row)
    for k, v in data.items():
        setattr(row, k, v)
    row.edited_at = now() if edited else None
    db.flush()
    return row, state


def import_bundle(db: Session, bundle: dict, *, edited: bool = False, keep_edited: bool = False) -> dict:
    """All or nothing: the caller commits, any ContentError leaves the database untouched."""
    if unknown := set(bundle) - set(ENTITIES) - {"version"}:
        raise ContentError(f"unknown sections: {sorted(unknown)}")
    stats = {"created": 0, "updated": 0, "kept": 0}
    for entity in ENTITIES:
        for i, raw in enumerate(bundle.get(entity) or []):
            _, state = upsert(db, entity, {"order": i, **raw}, edited=edited, keep_edited=keep_edited)
            stats[state] += 1
    return stats


def load_dir(root: str) -> dict:
    bundle: dict[str, list] = {}
    for path in sorted(Path(root).rglob("*.yaml")):
        doc = yaml.safe_load(path.read_text("utf-8")) or {}
        for key, rows in doc.items():
            seen = bundle.setdefault(key, [])
            seen += [{"order": len(seen) + i, **r} for i, r in enumerate(rows)]
    return bundle


def dump(row, entity: str) -> dict:
    schema, _, parents = ENTITIES[entity]
    return {f: getattr(getattr(row, f), "slug") if f in parents else getattr(row, f) for f in schema.model_fields}


def export_bundle(db: Session) -> dict:
    return {"version": 1, **{e: [dump(r, e) for r in db.scalars(select(m).order_by(m.order, m.id))] for e, (_, m, _) in ENTITIES.items()}}
