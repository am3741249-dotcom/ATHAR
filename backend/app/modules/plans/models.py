import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class UploadedPlan(Base):
    __tablename__ = "uploaded_plans"
    __table_args__ = (
        CheckConstraint(
            "extraction_status IN ('pending', 'processing', 'extracted', 'scanned_unsupported', 'failed')",
            name="ck_up_status",
        ),
        Index("idx_uploaded_plans_student", "student_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    major_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("majors.id", ondelete="RESTRICT"), nullable=False
    )
    university_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("universities.id", ondelete="SET NULL"), nullable=True
    )
    storage_key: Mapped[str] = mapped_column(String(500), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_hash_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    page_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    extraction_status: Mapped[str] = mapped_column(String(25), nullable=False, default="pending")
    error_message_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    extracted_courses: Mapped[list["ExtractedCourse"]] = relationship(
        back_populates="uploaded_plan", cascade="all, delete-orphan"
    )


class BackgroundJob(Base):
    __tablename__ = "background_jobs"
    __table_args__ = (
        CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed')",
            name="ck_bg_job_status",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    job_type: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="queued")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ExtractedCourse(Base):
    __tablename__ = "extracted_courses"
    __table_args__ = (
        CheckConstraint(
            "raw_status IN ('passed', 'in_progress', 'remaining', 'unknown')",
            name="ck_ec_status",
        ),
        CheckConstraint("raw_credits IS NULL OR raw_credits > 0", name="ck_ec_credits"),
        CheckConstraint("source_page >= 1", name="ck_ec_page"),
        CheckConstraint(
            "extraction_confidence >= 0 AND extraction_confidence <= 1",
            name="ck_ec_conf",
        ),
        Index("idx_extracted_plan", "uploaded_plan_id", "student_verified"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    uploaded_plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("uploaded_plans.id", ondelete="CASCADE"), nullable=False
    )
    raw_code: Mapped[str | None] = mapped_column(String(50), nullable=True)
    raw_title: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_credits: Mapped[Decimal | None] = mapped_column(Numeric(4, 2), nullable=True)
    raw_status: Mapped[str] = mapped_column(String(25), nullable=False, default="unknown")
    source_page: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    source_snippet: Mapped[str] = mapped_column(Text, nullable=False)
    snippet_verified_in_pdf: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    extraction_confidence: Mapped[Decimal] = mapped_column(
        Numeric(4, 3), nullable=False, default=Decimal("0.000")
    )
    student_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    student_edited: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    uploaded_plan: Mapped["UploadedPlan"] = relationship(back_populates="extracted_courses")
