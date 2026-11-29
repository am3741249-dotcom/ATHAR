import uuid
from datetime import datetime, timezone
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class StudentPracticalEvidence(Base):
    __tablename__ = "student_practical_evidences"
    __table_args__ = (
        CheckConstraint(
            "evidence_type IN ('capstone_project', 'practical_exam', 'verified_lab_assessment', 'portfolio_project')",
            name="ck_spe_type",
        ),
        CheckConstraint(
            "verification_status IN ('pending_review', 'verified', 'rejected')",
            name="ck_spe_status",
        ),
        CheckConstraint(
            "evaluation_score IS NULL OR (evaluation_score >= 0 AND evaluation_score <= 100)",
            name="ck_spe_score",
        ),
        CheckConstraint(
            "verification_status != 'verified' OR (verified_by_user_id IS NOT NULL AND verified_at IS NOT NULL)",
            name="ck_spe_verified_metadata",
        ),
        Index("idx_practical_ev_student_skill", "student_id", "skill_id", "verification_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    skill_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False
    )
    rubric_criterion_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("practical_rubric_criteria.id", ondelete="RESTRICT"), nullable=False
    )
    evidence_type: Mapped[str] = mapped_column(String(30), nullable=False)
    title_ar: Mapped[str] = mapped_column(String(250), nullable=False)
    artifact_url_or_ref: Mapped[str] = mapped_column(String(1000), nullable=False)
    evaluation_score: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(25), nullable=False, default="pending_review"
    )
    verified_by_user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid, ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    verifier_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
