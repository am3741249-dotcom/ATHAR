import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AtharError
from app.db.session import get_db
from app.modules.auth.dependencies import require_student
from app.modules.auth.models import User
from app.modules.mastery.models import StudentPracticalEvidence
from app.modules.skills_careers.models import PracticalRubricCriterion

router = APIRouter(prefix="/practical-evidences", tags=["practical-mastery"])


class SubmitPracticalEvidenceRequest(BaseModel):
    skill_id: uuid.UUID
    rubric_criterion_id: uuid.UUID
    evidence_type: Literal[
        "capstone_project", "practical_exam", "verified_lab_assessment", "portfolio_project"
    ]
    title_ar: str = Field(min_length=3, max_length=250)
    artifact_url_or_ref: str = Field(min_length=3, max_length=1000)


class PracticalEvidenceOut(BaseModel):
    id: uuid.UUID
    student_id: uuid.UUID
    skill_id: uuid.UUID
    rubric_criterion_id: uuid.UUID
    evidence_type: str
    title_ar: str
    artifact_url_or_ref: str
    evaluation_score: Decimal | None
    verification_status: str
    verified_at: datetime | None
    verifier_notes: str | None
    created_at: datetime


@router.post("", response_model=PracticalEvidenceOut, status_code=status.HTTP_201_CREATED)
async def submit_practical_evidence(
    payload: SubmitPracticalEvidenceRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    criterion = await db.get(PracticalRubricCriterion, payload.rubric_criterion_id)
    if not criterion or criterion.skill_id != payload.skill_id or not criterion.is_active:
        raise AtharError(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            code="INVALID_RUBRIC_CRITERION",
            message_ar="معيار التقييم المحدد غير مرتبط بهذه المهارة أو غير مفعل.",
        )

    ev = StudentPracticalEvidence(
        student_id=current_user.id,
        skill_id=payload.skill_id,
        rubric_criterion_id=payload.rubric_criterion_id,
        evidence_type=payload.evidence_type,
        title_ar=payload.title_ar.strip(),
        artifact_url_or_ref=payload.artifact_url_or_ref.strip(),
        verification_status="pending_review",
    )
    db.add(ev)
    await db.commit()
    await db.refresh(ev)
    return ev


@router.get("", response_model=list[PracticalEvidenceOut])
async def list_my_practical_evidences(
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(StudentPracticalEvidence)
        .where(StudentPracticalEvidence.student_id == current_user.id)
        .order_by(StudentPracticalEvidence.created_at.desc())
    )
    return list((await db.execute(stmt)).scalars().all())
