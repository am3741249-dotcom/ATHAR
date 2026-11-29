import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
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


class AnalysisReport(Base):
    __tablename__ = "analysis_reports"
    __table_args__ = (
        CheckConstraint(
            "status IN ('completed', 'insufficient_data', 'failed')",
            name="ck_ar_status",
        ),
        Index("idx_reports_student", "student_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    uploaded_plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("uploaded_plans.id", ondelete="CASCADE"), nullable=False
    )
    reference_plan_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("reference_plans.id", ondelete="RESTRICT"), nullable=False
    )
    career_path_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("career_paths.id", ondelete="RESTRICT"), nullable=True
    )
    status: Mapped[str] = mapped_column(String(25), nullable=False)
    alignment_computable: Mapped[bool] = mapped_column(Boolean, nullable=False)
    insufficient_data_reason_ar: Mapped[str | None] = mapped_column(Text, nullable=True)

    plan_alignment_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    mandatory_alignment_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    elective_alignment_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)

    theoretical_coverage_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    practical_curriculum_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    individual_mastery_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)

    metrics_breakdown_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    summary_ar: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)

    course_comparisons: Mapped[list["ReportCourseComparison"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )
    skill_assessments: Mapped[list["ReportSkillAssessment"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )
    recommendations: Mapped[list["ReportRecommendation"]] = relationship(
        back_populates="report", cascade="all, delete-orphan"
    )


class ReportCourseComparison(Base):
    __tablename__ = "report_course_comparisons"
    __table_args__ = (
        CheckConstraint(
            "match_status IN ('exact_match', 'equivalent_match', 'partial_match', 'missing_from_student', 'extra_elective')",
            name="ck_rcc_status",
        ),
        CheckConstraint(
            "match_method IN ('exact_code', 'normalized_title', 'trigram', 'semantic_verified', 'manual', 'none')",
            name="ck_rcc_method",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("analysis_reports.id", ondelete="CASCADE"), nullable=False
    )
    extracted_course_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("extracted_courses.id", ondelete="SET NULL"), nullable=True
    )
    reference_course_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("courses.id", ondelete="RESTRICT"), nullable=True
    )
    requirement_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    match_status: Mapped[str] = mapped_column(String(30), nullable=False)
    match_method: Mapped[str] = mapped_column(String(30), nullable=False)
    similarity_score: Mapped[Decimal | None] = mapped_column(Numeric(4, 3), nullable=True)
    credited_hours_applied: Mapped[Decimal] = mapped_column(
        Numeric(4, 2), nullable=False, default=Decimal("0")
    )
    evidence_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    explanation_ar: Mapped[str] = mapped_column(Text, nullable=False)

    report: Mapped["AnalysisReport"] = relationship(back_populates="course_comparisons")


class ReportSkillAssessment(Base):
    __tablename__ = "report_skill_assessments"
    __table_args__ = (
        UniqueConstraint("report_id", "skill_id", name="uq_report_skill"),
        CheckConstraint(
            "theoretical_curriculum_coverage IN ('not_covered', 'partial', 'covered')",
            name="ck_rsa_theo",
        ),
        CheckConstraint(
            "practical_curriculum_coverage IN ('none', 'partial', 'covered')",
            name="ck_rsa_prac",
        ),
        CheckConstraint(
            "verified_individual_mastery IN ('unverified', 'pending_review', 'verified')",
            name="ck_rsa_ind",
        ),
        CheckConstraint(
            "gap_severity IN ('none', 'minor', 'moderate', 'critical')",
            name="ck_rsa_gap",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("analysis_reports.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    theoretical_curriculum_coverage: Mapped[str] = mapped_column(String(20), nullable=False)
    practical_curriculum_coverage: Mapped[str] = mapped_column(String(20), nullable=False)
    verified_individual_mastery: Mapped[str] = mapped_column(String(20), nullable=False)
    practical_evidence_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("student_practical_evidences.id", ondelete="SET NULL"), nullable=True
    )
    gap_severity: Mapped[str] = mapped_column(String(20), nullable=False)
    evidence_json: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    explanation_ar: Mapped[str] = mapped_column(Text, nullable=False)

    report: Mapped["AnalysisReport"] = relationship(back_populates="skill_assessments")


class ReportRecommendation(Base):
    __tablename__ = "report_recommendations"
    __table_args__ = (
        CheckConstraint(
            "target_gap_axis IN ('theoretical', 'practical_curriculum', 'individual_mastery')",
            name="ck_rr_axis",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("analysis_reports.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    learning_resource_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("learning_resources.id", ondelete="RESTRICT"), nullable=False
    )
    priority_rank: Mapped[int] = mapped_column(Integer, nullable=False)
    target_gap_axis: Mapped[str] = mapped_column(String(30), nullable=False)
    reason_ar: Mapped[str] = mapped_column(Text, nullable=False)

    report: Mapped["AnalysisReport"] = relationship(back_populates="recommendations")
