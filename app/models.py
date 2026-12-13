from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

STATUSES = ('draft', 'supervisor_review', 'supervisor_checked', 'revision', 'checks', 'checks_done', 'admitted', 'rejected', 'expired')


def utcnow():
    return datetime.now(timezone.utc)


class Thesis(Base):
    __tablename__ = 'theses'
    __table_args__ = (CheckConstraint('status IN (' + ','.join(repr(x) for x in STATUSES) + ')', name='ck_theses_status'),)

    id: Mapped[UUID] = mapped_column(Uuid, primary_key=True, default=uuid4)
    number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, index=True, default='draft')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    student_name: Mapped[str] = mapped_column(String(150), nullable=False)
    group_name: Mapped[str] = mapped_column(String(40), nullable=False)
    supervisor_name: Mapped[str] = mapped_column(String(150), nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    document_url: Mapped[str] = mapped_column(String(1000), nullable=False)
    supervisor_approved: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    norm_passed: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    review_positive: Mapped[bool | None] = mapped_column(Boolean, nullable=True)


class History(Base):
    __tablename__ = 'thesis_history'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    thesis_id: Mapped[UUID] = mapped_column(ForeignKey('theses.id'), nullable=False, index=True)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    actor: Mapped[str] = mapped_column(String(150), nullable=False)
    comment: Mapped[str] = mapped_column(Text, nullable=False, default='')
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
