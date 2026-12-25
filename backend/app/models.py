"""Database schema. Content tables are keyed by a stable `slug`, so imports are idempotent."""
from datetime import date, datetime, timezone

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now(timezone.utc)


def pk():
    return mapped_column(Integer, primary_key=True)


def ts(**kw):
    return mapped_column(DateTime(timezone=True), **kw)


# ---------- accounts ----------
class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = pk()
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    settings: Mapped[dict] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = ts(default=now)


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    jti: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expires_at: Mapped[datetime] = ts()
    revoked_at: Mapped[datetime | None] = ts(nullable=True)


class LoginFailure(Base):
    __tablename__ = "login_failures"
    id: Mapped[int] = pk()
    key: Mapped[str] = mapped_column(String(320), index=True)
    at: Mapped[datetime] = ts(default=now)


# ---------- content ----------
class ContentMixin:
    id: Mapped[int] = pk()
    slug: Mapped[str] = mapped_column(String(120), unique=True)
    order: Mapped[int] = mapped_column(Integer, default=0)
    # Set when a row is edited in the admin UI; the file importer then leaves it alone.
    edited_at: Mapped[datetime | None] = ts(nullable=True)


class Track(ContentMixin, Base):
    __tablename__ = "tracks"
    title: Mapped[str] = mapped_column(String(200))
    title_en: Mapped[str] = mapped_column(String(200), default="")
    summary: Mapped[str] = mapped_column(Text, default="")
    why: Mapped[str] = mapped_column(Text, default="")
    prereqs: Mapped[list] = mapped_column(JSONB, default=list)
    courses: Mapped[list["Course"]] = relationship(back_populates="track", order_by="Course.order", cascade="all, delete-orphan")


class Course(ContentMixin, Base):
    __tablename__ = "courses"
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text, default="")
    level: Mapped[str] = mapped_column(String(20), default="intermediate")
    track: Mapped[Track] = relationship(back_populates="courses")
    modules: Mapped[list["Module"]] = relationship(back_populates="course", order_by="Module.order", cascade="all, delete-orphan")


class Module(ContentMixin, Base):
    __tablename__ = "modules"
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text, default="")
    course: Mapped[Course] = relationship(back_populates="modules")
    lessons: Mapped[list["Lesson"]] = relationship(back_populates="module", order_by="Lesson.order", cascade="all, delete-orphan")


class Lesson(ContentMixin, Base):
    __tablename__ = "lessons"
    module_id: Mapped[int] = mapped_column(ForeignKey("modules.id", ondelete="CASCADE"), index=True)
    chapter: Mapped[str] = mapped_column(String(200), default="")
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text, default="")
    minutes: Mapped[int] = mapped_column(Integer, default=20)
    # "published" has a body; "planned" is an outline entry and is shown as such.
    status: Mapped[str] = mapped_column(String(12), default="planned")
    blocks: Mapped[list] = mapped_column(JSONB, default=list)
    references: Mapped[list] = mapped_column(JSONB, default=list)
    concepts: Mapped[list] = mapped_column(JSONB, default=list)
    module: Mapped[Module] = relationship(back_populates="lessons")


class Concept(ContentMixin, Base):
    __tablename__ = "concepts"
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    track: Mapped[Track] = relationship()


class Question(ContentMixin, Base):
    __tablename__ = "questions"
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"), index=True)
    lesson_slug: Mapped[str | None] = mapped_column(String(120), index=True, nullable=True)
    type: Mapped[str] = mapped_column(String(20))
    difficulty: Mapped[int] = mapped_column(Integer, default=2)
    prompt: Mapped[str] = mapped_column(Text)
    code: Mapped[str] = mapped_column(Text, default="")
    options: Mapped[list] = mapped_column(JSONB, default=list)
    answer: Mapped[dict] = mapped_column(JSONB, default=dict)
    explanation: Mapped[str] = mapped_column(Text, default="")
    misconception: Mapped[str] = mapped_column(Text, default="")
    criteria: Mapped[str] = mapped_column(Text, default="")
    concepts: Mapped[list] = mapped_column(JSONB, default=list)
    track: Mapped[Track] = relationship()


class Flashcard(ContentMixin, Base):
    __tablename__ = "flashcards"
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"), index=True)
    front: Mapped[str] = mapped_column(Text)
    back: Mapped[str] = mapped_column(Text)
    concepts: Mapped[list] = mapped_column(JSONB, default=list)
    track: Mapped[Track] = relationship()


class Lab(ContentMixin, Base):
    __tablename__ = "labs"
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    area: Mapped[str] = mapped_column(String(60), default="")
    difficulty: Mapped[int] = mapped_column(Integer, default=2)
    minutes: Mapped[int] = mapped_column(Integer, default=20)
    scenario: Mapped[str] = mapped_column(Text, default="")
    # [{id, title, hints: [..]}]; ids match what the check script reports.
    tasks: Mapped[list] = mapped_column(JSONB, default=list)
    setup: Mapped[str] = mapped_column(Text, default="")
    check: Mapped[str] = mapped_column(Text, default="")
    debrief: Mapped[str] = mapped_column(Text, default="")
    concepts: Mapped[list] = mapped_column(JSONB, default=list)
    track: Mapped[Track] = relationship()


class Project(ContentMixin, Base):
    __tablename__ = "projects"
    track_id: Mapped[int] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    brief: Mapped[str] = mapped_column(Text, default="")
    requirements: Mapped[list] = mapped_column(JSONB, default=list)
    milestones: Mapped[list] = mapped_column(JSONB, default=list)
    rubric: Mapped[list] = mapped_column(JSONB, default=list)
    track: Mapped[Track] = relationship()


class Asset(Base):
    __tablename__ = "assets"
    id: Mapped[int] = pk()
    filename: Mapped[str] = mapped_column(String(80), unique=True)
    label: Mapped[str] = mapped_column(String(200), default="")
    mime: Mapped[str] = mapped_column(String(40))
    size: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = ts(default=now)


# ---------- learning records ----------
def owner():
    return mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)


class LessonProgress(Base):
    __tablename__ = "lesson_progress"
    __table_args__ = (UniqueConstraint("user_id", "lesson_slug"),)
    id: Mapped[int] = pk()
    user_id: Mapped[int] = owner()
    lesson_slug: Mapped[str] = mapped_column(String(120))
    opened_at: Mapped[datetime] = ts(default=now)
    last_seen_at: Mapped[datetime] = ts(default=now)
    seconds: Mapped[int] = mapped_column(Integer, default=0)
    completed_at: Mapped[datetime | None] = ts(nullable=True)
    notes: Mapped[str] = mapped_column(Text, default="")


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (Index("ix_attempts_user_question", "user_id", "question_slug"),)
    id: Mapped[int] = pk()
    user_id: Mapped[int] = owner()
    question_slug: Mapped[str] = mapped_column(String(120))
    concepts: Mapped[list] = mapped_column(JSONB, default=list)
    source: Mapped[str] = mapped_column(String(12), default="lesson")
    exam_id: Mapped[int | None] = mapped_column(ForeignKey("exams.id", ondelete="CASCADE"), nullable=True)
    response: Mapped[dict] = mapped_column(JSONB, default=dict)
    score: Mapped[float] = mapped_column(Float)
    at: Mapped[datetime] = ts(default=now)


class Exam(Base):
    __tablename__ = "exams"
    id: Mapped[int] = pk()
    user_id: Mapped[int] = owner()
    kind: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(200))
    scope: Mapped[dict] = mapped_column(JSONB, default=dict)
    question_slugs: Mapped[list] = mapped_column(JSONB, default=list)
    lab_slugs: Mapped[list] = mapped_column(JSONB, default=list)
    responses: Mapped[dict] = mapped_column(JSONB, default=dict)
    results: Mapped[dict] = mapped_column(JSONB, default=dict)
    started_at: Mapped[datetime] = ts(default=now)
    deadline: Mapped[datetime | None] = ts(nullable=True)
    submitted_at: Mapped[datetime | None] = ts(nullable=True)
    score: Mapped[float | None] = mapped_column(Float, nullable=True)


class LabSession(Base):
    __tablename__ = "lab_sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    user_id: Mapped[int] = owner()
    lab_slug: Mapped[str] = mapped_column(String(120), index=True)
    started_at: Mapped[datetime] = ts(default=now)
    expires_at: Mapped[datetime] = ts()
    ended_at: Mapped[datetime | None] = ts(nullable=True)
    passed_at: Mapped[datetime | None] = ts(nullable=True)
    results: Mapped[list] = mapped_column(JSONB, default=list)
    checks: Mapped[int] = mapped_column(Integer, default=0)
    hints: Mapped[dict] = mapped_column(JSONB, default=dict)


class CardState(Base):
    __tablename__ = "card_states"
    __table_args__ = (UniqueConstraint("user_id", "card_slug"),)
    id: Mapped[int] = pk()
    user_id: Mapped[int] = owner()
    card_slug: Mapped[str] = mapped_column(String(120))
    ease: Mapped[float] = mapped_column(Float, default=2.5)
    interval_days: Mapped[int] = mapped_column(Integer, default=0)
    reps: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)
    due_at: Mapped[datetime] = ts(default=now)
    last_at: Mapped[datetime | None] = ts(nullable=True)


class ProjectProgress(Base):
    __tablename__ = "project_progress"
    __table_args__ = (UniqueConstraint("user_id", "project_slug"),)
    id: Mapped[int] = pk()
    user_id: Mapped[int] = owner()
    project_slug: Mapped[str] = mapped_column(String(120))
    # {milestone_id: {done, evidence, notes, at}}
    milestones: Mapped[dict] = mapped_column(JSONB, default=dict)
    rubric: Mapped[dict] = mapped_column(JSONB, default=dict)
    updated_at: Mapped[datetime] = ts(default=now)


class StudyDay(Base):
    __tablename__ = "study_days"
    __table_args__ = (UniqueConstraint("user_id", "day"),)
    id: Mapped[int] = pk()
    user_id: Mapped[int] = owner()
    day: Mapped[date] = mapped_column(Date)
    seconds: Mapped[int] = mapped_column(Integer, default=0)
    last_ping_at: Mapped[datetime] = ts(default=now)
