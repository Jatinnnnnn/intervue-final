"""ORM models: the normalised database schema of Intervue.

Nine tables, third normal form, stored in one local SQLite file (intervue.sqlite3).

    users ──┬── auth_sessions
            ├── resumes ──┐
            └── interviews ─┬── questions ── answers ── evaluations ── evaluation_criteria
                            └── interview_reports

Why separate tables instead of one big row: scores, criteria and reports can be
queried and averaged with SQL (GROUP BY, JOIN) without parsing JSON in Python.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (JSON, CheckConstraint, DateTime, Enum, ForeignKey, Index,
                        Integer, MetaData, Numeric, SmallInteger, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ROLES = ('Python Backend Developer', 'Frontend Developer', 'Software Engineer')
DIFFICULTIES = ('Beginner', 'Intermediate', 'Advanced')
TYPES = ('Mixed', 'Technical', 'HR')
CRITERIA = ('relevance', 'correctness', 'completeness', 'clarity')
STATUSES = ('in_progress', 'completed')
RESUME_SOURCES = ('pdf', 'pasted')

def utcnow() -> datetime:
    """Naive UTC timestamp; converted to an ISO string with offset for the browser."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# Predictable constraint/index names: pk_, fk_, uq_, ix_, ck_ (visible in schema.sql).
NAMING_CONVENTION = {
    'ix': 'ix_%(table_name)s_%(column_0_N_name)s',
    'uq': 'uq_%(table_name)s_%(column_0_N_name)s',
    'ck': 'ck_%(table_name)s_%(constraint_name)s',
    'fk': 'fk_%(table_name)s_%(column_0_name)s',
    'pk': 'pk_%(table_name)s',
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class User(Base):
    __tablename__ = 'users'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(60), nullable=False)
    email: Mapped[str] = mapped_column(String(190), nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(DateTime)

    sessions: Mapped[list['AuthSession']] = relationship(back_populates='user', cascade='all, delete-orphan')
    resumes: Mapped[list['Resume']] = relationship(back_populates='user', cascade='all, delete-orphan')
    interviews: Mapped[list['Interview']] = relationship(back_populates='user', cascade='all, delete-orphan')


class AuthSession(Base):
    """One row per signed-in browser. Deleting the row logs that browser out."""

    __tablename__ = 'auth_sessions'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped['User'] = relationship(back_populates='sessions')

    __table_args__ = (Index('ix_auth_sessions_user', 'user_id'),
                      Index('ix_auth_sessions_expires', 'expires_at'))


class Resume(Base):
    """Resume text used to shape one or more interviews. The PDF file itself is not stored."""

    __tablename__ = 'resumes'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[str] = mapped_column(Enum(*RESUME_SOURCES, native_enum=False, create_constraint=True, length=10, name='resume_source_values'), nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    resume_text: Mapped[str] = mapped_column(Text, nullable=False)
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    user: Mapped['User'] = relationship(back_populates='resumes')
    interviews: Mapped[list['Interview']] = relationship(back_populates='resume')

    __table_args__ = (Index('ix_resumes_user', 'user_id', 'uploaded_at'),)


class Interview(Base):
    """One practice session: settings + generated questions + its final report."""

    __tablename__ = 'interviews'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), nullable=False)
    resume_id: Mapped[int | None] = mapped_column(ForeignKey('resumes.id', ondelete='SET NULL'))
    role: Mapped[str] = mapped_column(Enum(*ROLES, native_enum=False, create_constraint=True, length=40, name='role_values'), nullable=False)
    difficulty: Mapped[str] = mapped_column(Enum(*DIFFICULTIES, native_enum=False, create_constraint=True, length=15, name='difficulty_values'), nullable=False)
    interview_type: Mapped[str] = mapped_column(Enum(*TYPES, native_enum=False, create_constraint=True, length=15, name='interview_type_values'), nullable=False)
    status: Mapped[str] = mapped_column(Enum(*STATUSES, native_enum=False, create_constraint=True, length=15, name='status_values'), nullable=False, default='in_progress')
    ai_provider: Mapped[str] = mapped_column(String(20), nullable=False)
    ai_model: Mapped[str] = mapped_column(String(120), nullable=False)
    overall_score: Mapped[float | None] = mapped_column(Numeric(4, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped['User'] = relationship(back_populates='interviews')
    resume: Mapped['Resume | None'] = relationship(back_populates='interviews')
    questions: Mapped[list['Question']] = relationship(back_populates='interview', cascade='all, delete-orphan',
                                                       order_by='Question.position')
    report: Mapped['InterviewReport | None'] = relationship(back_populates='interview', cascade='all, delete-orphan',
                                                            uselist=False)

    __table_args__ = (Index('ix_interviews_user_created', 'user_id', 'created_at'),)


class Question(Base):
    """A single AI-generated question. Position 1..5 keeps the order stable."""

    __tablename__ = 'questions'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey('interviews.id', ondelete='CASCADE'), nullable=False)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    interview: Mapped['Interview'] = relationship(back_populates='questions')
    answer: Mapped['Answer | None'] = relationship(back_populates='question', cascade='all, delete-orphan',
                                                   uselist=False)

    __table_args__ = (UniqueConstraint('interview_id', 'position', name='uq_question_position'),
                      CheckConstraint('position BETWEEN 1 AND 5', name='ck_question_position'))


class Answer(Base):
    """The candidate's submitted answer; one answer per question."""

    __tablename__ = 'answers'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    question_id: Mapped[int] = mapped_column(ForeignKey('questions.id', ondelete='CASCADE'), nullable=False, unique=True)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    question: Mapped['Question'] = relationship(back_populates='answer')
    evaluation: Mapped['Evaluation | None'] = relationship(back_populates='answer', cascade='all, delete-orphan',
                                                           uselist=False)


class Evaluation(Base):
    """AI feedback for one answer: overall answer score + narrative feedback."""

    __tablename__ = 'evaluations'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    answer_id: Mapped[int] = mapped_column(ForeignKey('answers.id', ondelete='CASCADE'), nullable=False, unique=True)
    score: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)
    feedback: Mapped[str] = mapped_column(Text, nullable=False)
    strengths: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    improvements: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    suggested_answer: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    answer: Mapped['Answer'] = relationship(back_populates='evaluation')
    criteria: Mapped[list['EvaluationCriterion']] = relationship(back_populates='evaluation',
                                                                 cascade='all, delete-orphan')
    __table_args__ = (CheckConstraint('score >= 0 AND score <= 10', name='ck_evaluation_score'),)


class EvaluationCriterion(Base):
    """One rubric row (relevance / correctness / completeness / clarity) with its score."""

    __tablename__ = 'evaluation_criteria'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    evaluation_id: Mapped[int] = mapped_column(ForeignKey('evaluations.id', ondelete='CASCADE'), nullable=False)
    criterion: Mapped[str] = mapped_column(Enum(*CRITERIA, native_enum=False, create_constraint=True, length=15, name='criterion_values'), nullable=False)
    score: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)

    evaluation: Mapped['Evaluation'] = relationship(back_populates='criteria')

    __table_args__ = (UniqueConstraint('evaluation_id', 'criterion', name='uq_evaluation_criterion'),
                      CheckConstraint('score >= 0 AND score <= 10', name='ck_criterion_score'))


class InterviewReport(Base):
    """Session-level result: overall score, four category averages and next steps."""

    __tablename__ = 'interview_reports'

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    interview_id: Mapped[int] = mapped_column(ForeignKey('interviews.id', ondelete='CASCADE'), nullable=False, unique=True)
    overall_score: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)
    relevance_avg: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)
    correctness_avg: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)
    completeness_avg: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)
    clarity_avg: Mapped[float] = mapped_column(Numeric(4, 2), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    next_steps: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)
    generated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False, default=utcnow)

    interview: Mapped['Interview'] = relationship(back_populates='report')
    __table_args__ = (CheckConstraint('overall_score >= 0 AND overall_score <= 10', name='ck_report_score'),)
