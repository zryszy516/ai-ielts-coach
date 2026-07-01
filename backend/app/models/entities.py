from datetime import date, datetime
from enum import Enum
from typing import List, Optional

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class TaskStatus(str, Enum):
    not_started = "not_started"
    in_progress = "in_progress"
    completed = "completed"
    skipped = "skipped"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    nickname: Mapped[str] = mapped_column(String(80), default="雅思学习者")
    current_score: Mapped[float] = mapped_column(Float, default=5.5)
    target_score: Mapped[float] = mapped_column(Float, default=7.0)
    listening_score: Mapped[float] = mapped_column(Float, default=5.5)
    reading_score: Mapped[float] = mapped_column(Float, default=5.5)
    writing_score: Mapped[float] = mapped_column(Float, default=5.0)
    speaking_score: Mapped[float] = mapped_column(Float, default=5.0)
    daily_study_minutes: Mapped[int] = mapped_column(Integer, default=90)
    exam_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    weak_modules: Mapped[str] = mapped_column(String(255), default="写作,口语")
    preferences: Mapped[str] = mapped_column(Text, default="偏好短时高专注训练，并希望获得可执行的反馈。")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    tasks: Mapped[List["StudyTask"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    records: Mapped[List["StudyRecord"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    learning_logs: Mapped[List["LearningLog"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    vocabulary_logs: Mapped[List["VocabularyLog"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    vocabulary_items: Mapped[List["VocabularyItem"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    coach_messages: Mapped[List["CoachChatMessage"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    writing_corrections: Mapped[List["WritingCorrection"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    speaking_questions: Mapped[List["SpeakingQuestion"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    speaking_sessions: Mapped[List["SpeakingPracticeSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    daily_focus_sessions: Mapped[List["DailyFocusSession"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class ActionTemplate(Base):
    __tablename__ = "action_templates"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(160))
    module: Mapped[str] = mapped_column(String(40), index=True)
    action_type: Mapped[str] = mapped_column(String(80))
    description: Mapped[str] = mapped_column(Text)
    difficulty: Mapped[str] = mapped_column(String(40), default="Medium")
    estimated_minutes: Mapped[int] = mapped_column(Integer, default=30)
    material_type: Mapped[str] = mapped_column(String(80), default="Practice set")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    tasks: Mapped[List["StudyTask"]] = relationship(back_populates="template")


class LearningMaterial(Base):
    __tablename__ = "learning_materials"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(180))
    module: Mapped[str] = mapped_column(String(40), index=True)
    material_type: Mapped[str] = mapped_column(String(80), default="策略资料")
    source: Mapped[str] = mapped_column(String(255), default="")
    content: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    chunks: Mapped[List["MaterialChunk"]] = relationship(
        back_populates="material", cascade="all, delete-orphan", order_by="MaterialChunk.chunk_index"
    )


class MaterialChunk(Base):
    __tablename__ = "material_chunks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    material_id: Mapped[int] = mapped_column(ForeignKey("learning_materials.id"))
    chunk_index: Mapped[int] = mapped_column(Integer)
    module: Mapped[str] = mapped_column(String(40), index=True)
    title: Mapped[str] = mapped_column(String(180))
    content: Mapped[str] = mapped_column(Text)
    keywords: Mapped[str] = mapped_column(String(500), default="")

    material: Mapped[LearningMaterial] = relationship(back_populates="chunks")


class StudyTask(Base):
    __tablename__ = "study_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    template_id: Mapped[int] = mapped_column(ForeignKey("action_templates.id"))
    title: Mapped[str] = mapped_column(String(160))
    module: Mapped[str] = mapped_column(String(40), index=True)
    description: Mapped[str] = mapped_column(Text)
    recommended_material: Mapped[str] = mapped_column(String(160))
    estimated_minutes: Mapped[int] = mapped_column(Integer)
    difficulty: Mapped[str] = mapped_column(String(40), default="Medium")
    status: Mapped[str] = mapped_column(String(40), default=TaskStatus.not_started.value)
    planned_date: Mapped[date] = mapped_column(Date, index=True)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    skipped_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="tasks")
    template: Mapped[ActionTemplate] = relationship(back_populates="tasks")
    record: Mapped[Optional["StudyRecord"]] = relationship(back_populates="task", cascade="all, delete-orphan", uselist=False)


class StudyRecord(Base):
    __tablename__ = "study_records"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    task_id: Mapped[int] = mapped_column(ForeignKey("study_tasks.id"), unique=True)
    module: Mapped[str] = mapped_column(String(40), index=True)
    actual_minutes: Mapped[int] = mapped_column(Integer)
    accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_tags: Mapped[str] = mapped_column(String(255), default="")
    reflection: Mapped[str] = mapped_column(Text, default="")
    issues: Mapped[str] = mapped_column(Text, default="")
    ai_feedback: Mapped[str] = mapped_column(Text)
    completed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="records")
    task: Mapped[StudyTask] = relationship(back_populates="record")


class LearningLog(Base):
    __tablename__ = "learning_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str] = mapped_column(String(160), default="学习记录")
    module: Mapped[str] = mapped_column(String(40), index=True)
    actual_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    accuracy: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    quality_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    error_tags: Mapped[str] = mapped_column(String(255), default="")
    reflection: Mapped[str] = mapped_column(Text, default="")
    issues: Mapped[str] = mapped_column(Text, default="")
    raw_note: Mapped[str] = mapped_column(Text, default="")
    ai_feedback: Mapped[str] = mapped_column(Text, default="")
    source: Mapped[str] = mapped_column(String(40), default="manual")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship(back_populates="learning_logs")


class VocabularyLog(Base):
    __tablename__ = "vocabulary_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    word_count: Mapped[int] = mapped_column(Integer, default=0)
    note: Mapped[str] = mapped_column(Text, default="")
    log_date: Mapped[date] = mapped_column(Date, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship(back_populates="vocabulary_logs")


class VocabularyItem(Base):
    __tablename__ = "vocabulary_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    word: Mapped[str] = mapped_column(String(80), index=True)
    meaning: Mapped[str] = mapped_column(Text, default="")
    example: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(40), default="active", index=True)
    source_note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    mastered_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped[User] = relationship(back_populates="vocabulary_items")


class CoachChatMessage(Base):
    __tablename__ = "coach_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    role: Mapped[str] = mapped_column(String(20), index=True)
    content: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    user: Mapped[User] = relationship(back_populates="coach_messages")


class WritingCorrection(Base):
    __tablename__ = "writing_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    task_type: Mapped[str] = mapped_column(String(40), default="Task 2", index=True)
    task_category: Mapped[str] = mapped_column(String(40), default="大作文", index=True)
    question_type: Mapped[str] = mapped_column(String(80), default="观点类", index=True)
    prompt: Mapped[str] = mapped_column(Text)
    image_url: Mapped[str] = mapped_column(String(500), default="")
    essay: Mapped[str] = mapped_column(Text)
    estimated_band: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    task_response: Mapped[str] = mapped_column(Text, default="")
    coherence_cohesion: Mapped[str] = mapped_column(Text, default="")
    lexical_resource: Mapped[str] = mapped_column(Text, default="")
    grammar_range_accuracy: Mapped[str] = mapped_column(Text, default="")
    strengths: Mapped[str] = mapped_column(Text, default="")
    issues: Mapped[str] = mapped_column(Text, default="")
    improvement_plan: Mapped[str] = mapped_column(Text, default="")
    rewrite_sample: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    user: Mapped[User] = relationship(back_populates="writing_corrections")


class SpeakingQuestion(Base):
    __tablename__ = "speaking_questions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    part: Mapped[str] = mapped_column(String(40), default="Part 2", index=True)
    topic: Mapped[str] = mapped_column(String(120), default="未分类", index=True)
    title: Mapped[str] = mapped_column(String(220))
    prompt: Mapped[str] = mapped_column(Text)
    cue_points: Mapped[str] = mapped_column(Text, default="")
    source_title: Mapped[str] = mapped_column(String(180), default="")
    status: Mapped[str] = mapped_column(String(40), default="not_practiced", index=True)
    practice_count: Mapped[int] = mapped_column(Integer, default=0)
    last_practiced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    user: Mapped[User] = relationship(back_populates="speaking_questions")
    sessions: Mapped[List["SpeakingPracticeSession"]] = relationship(
        back_populates="question", cascade="all, delete-orphan", order_by="SpeakingPracticeSession.created_at.desc()"
    )


class SpeakingPracticeSession(Base):
    __tablename__ = "speaking_practice_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    question_id: Mapped[int] = mapped_column(ForeignKey("speaking_questions.id"), index=True)
    audio_url: Mapped[str] = mapped_column(String(500), default="")
    transcript: Mapped[str] = mapped_column(Text, default="")
    transcript_timestamps: Mapped[str] = mapped_column(Text, default="")
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0)
    feedback: Mapped[str] = mapped_column(Text, default="")
    fluency_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    coherence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    lexical_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    grammar_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    speech_rate_wpm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    pause_count: Mapped[int] = mapped_column(Integer, default=0)
    max_pause_ms: Mapped[int] = mapped_column(Integer, default=0)
    pronunciation_note: Mapped[str] = mapped_column(Text, default="")
    issue_tags: Mapped[str] = mapped_column(String(255), default="")
    next_drill: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    user: Mapped[User] = relationship(back_populates="speaking_sessions")
    question: Mapped[SpeakingQuestion] = relationship(back_populates="sessions")


class DailyFocusSession(Base):
    __tablename__ = "daily_focus_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    focus_date: Mapped[date] = mapped_column(Date, index=True)
    module: Mapped[str] = mapped_column(String(40), default="Speaking")
    title: Mapped[str] = mapped_column(String(160), default="今日 15 分钟口语训练")
    status: Mapped[str] = mapped_column(String(40), default="not_started", index=True)
    planned_minutes: Mapped[int] = mapped_column(Integer, default=15)
    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    interrupted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    user: Mapped[User] = relationship(back_populates="daily_focus_sessions")
