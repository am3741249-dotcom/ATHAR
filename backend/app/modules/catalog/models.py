import uuid
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class University(Base):
    __tablename__ = "universities"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    country: Mapped[str] = mapped_column(String(100), nullable=False)
    official_website: Mapped[str | None] = mapped_column(String(500), nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)


class Major(Base):
    __tablename__ = "majors"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[str] = mapped_column(String(200), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    description_ar: Mapped[str] = mapped_column(Text, nullable=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    reference_plans: Mapped[list["ReferencePlan"]] = relationship(back_populates="major")


class ReferencePlan(Base):
    __tablename__ = "reference_plans"
    __table_args__ = (
        CheckConstraint(
            "plan_scope IN ('university_specific', 'standard_benchmark')",
            name="ck_ref_plan_scope",
        ),
        CheckConstraint(
            "verification_status IN ('draft', 'under_review', 'verified', 'rejected', 'archived')",
            name="ck_ref_plan_verif_status",
        ),
        CheckConstraint("total_credits > 0", name="ck_ref_plan_total_credits"),
        CheckConstraint(
            "mandatory_credits_required >= 0 AND elective_credits_required >= 0",
            name="ck_ref_plan_non_neg_credits",
        ),
        CheckConstraint(
            "mandatory_credits_required + elective_credits_required = total_credits",
            name="ck_ref_plan_credit_sum",
        ),
        CheckConstraint(
            "plan_scope = 'standard_benchmark' OR university_id IS NOT NULL",
            name="ck_ref_plan_univ_required",
        ),
        CheckConstraint(
            "source_url IS NOT NULL OR source_document_ref IS NOT NULL",
            name="ck_ref_plan_source_required",
        ),
        CheckConstraint(
            "NOT is_published OR (verification_status = 'verified' AND reviewed_by_user_id IS NOT NULL AND reviewed_at IS NOT NULL)",
            name="ck_ref_plan_publish_requires_verified",
        ),
        Index("idx_ref_plans_major_pub", "major_id", "is_published", "verification_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    major_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("majors.id", ondelete="RESTRICT"), nullable=False
    )
    university_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("universities.id", ondelete="RESTRICT"), nullable=True
    )
    plan_scope: Mapped[str] = mapped_column(String(30), nullable=False)
    university_name_display: Mapped[str] = mapped_column(String(200), nullable=False)
    title_ar: Mapped[str] = mapped_column(String(250), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    total_credits: Mapped[int] = mapped_column(Integer, nullable=False)
    mandatory_credits_required: Mapped[int] = mapped_column(Integer, nullable=False)
    elective_credits_required: Mapped[int] = mapped_column(Integer, nullable=False)

    # Provenance & governance
    source_title: Mapped[str] = mapped_column(String(250), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    source_document_ref: Mapped[str | None] = mapped_column(String(500), nullable=True)
    academic_year: Mapped[str] = mapped_column(String(20), nullable=False)
    collected_at: Mapped[date] = mapped_column(Date, nullable=False)
    collected_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verification_status: Mapped[str] = mapped_column(String(30), nullable=False, default="draft")
    reviewed_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    major: Mapped["Major"] = relationship(back_populates="reference_plans")
    plan_courses: Mapped[list["ReferencePlanCourse"]] = relationship(
        back_populates="reference_plan", cascade="all, delete-orphan"
    )


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint("university_id", "normalized_code", name="uq_course_univ_code"),
        CheckConstraint("credit_hours > 0", name="ck_course_credits_pos"),
        CheckConstraint("theory_hours >= 0 AND practical_hours >= 0", name="ck_course_hours_nonneg"),
        CheckConstraint("level IS NULL OR (level >= 1 AND level <= 10)", name="ck_course_level"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    university_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("universities.id", ondelete="RESTRICT"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    normalized_code: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    title_ar: Mapped[str] = mapped_column(String(250), nullable=False)
    title_en: Mapped[str | None] = mapped_column(String(250), nullable=True)
    normalized_title: Mapped[str] = mapped_column(String(250), nullable=False, index=True)
    description_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    credit_hours: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False)
    theory_hours: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, default=Decimal("0"))
    practical_hours: Mapped[Decimal] = mapped_column(Numeric(4, 2), nullable=False, default=Decimal("0"))
    level: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    learning_outcomes: Mapped[list["LearningOutcome"]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )


class ReferencePlanCourse(Base):
    __tablename__ = "reference_plan_courses"
    __table_args__ = (
        UniqueConstraint("reference_plan_id", "course_id", name="uq_plan_course"),
        CheckConstraint(
            "requirement_type IN ('mandatory', 'elective', 'general')",
            name="ck_ref_plan_course_req_type",
        ),
        CheckConstraint(
            "recommended_semester IS NULL OR (recommended_semester >= 1 AND recommended_semester <= 12)",
            name="ck_ref_plan_course_sem",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    reference_plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("reference_plans.id", ondelete="CASCADE"), nullable=False
    )
    course_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False
    )
    requirement_type: Mapped[str] = mapped_column(String(20), nullable=False)
    recommended_semester: Mapped[int | None] = mapped_column(Integer, nullable=True)
    elective_group_code: Mapped[str | None] = mapped_column(String(40), nullable=True)

    reference_plan: Mapped["ReferencePlan"] = relationship(back_populates="plan_courses")
    course: Mapped["Course"] = relationship()


class LearningOutcome(Base):
    __tablename__ = "learning_outcomes"
    __table_args__ = (
        UniqueConstraint("course_id", "code", name="uq_course_outcome"),
        CheckConstraint(
            "bloom_level IN ('remember', 'understand', 'apply', 'analyze', 'evaluate', 'create')",
            name="ck_lo_bloom",
        ),
        CheckConstraint(
            "outcome_domain IN ('theoretical', 'practical', 'both')",
            name="ck_lo_domain",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    course_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("courses.id", ondelete="CASCADE"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(30), nullable=False)
    description_ar: Mapped[str] = mapped_column(Text, nullable=False)
    bloom_level: Mapped[str] = mapped_column(String(30), nullable=False)
    outcome_domain: Mapped[str] = mapped_column(String(20), nullable=False)

    course: Mapped["Course"] = relationship(back_populates="learning_outcomes")
