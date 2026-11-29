import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AtharError
from app.core.normalization import normalize_course_code, normalize_text
from app.db.session import get_db
from app.modules.auth.dependencies import require_admin
from app.modules.auth.models import AuditLog, User
from app.modules.catalog.models import (
    Course,
    LearningOutcome,
    Major,
    ReferencePlan,
    ReferencePlanCourse,
    University,
)
from app.modules.catalog.schemas import (
    AdminAttachCourseToPlan,
    AdminCreateCourse,
    AdminCreateLearningOutcome,
    AdminCreateMajor,
    AdminCreateReferencePlan,
    AdminCreateUniversity,
    AdminVerifyPlanRequest,
    ReferencePlanSummaryOut,
)
from app.modules.mastery.models import StudentPracticalEvidence
from app.modules.skills_careers.models import (
    CareerPath,
    CareerPathSkill,
    CourseSkillMapping,
    LearningResource,
    PracticalRubricCriterion,
    Skill,
    SkillResource,
)

router = APIRouter(prefix="/admin", tags=["admin"])


async def _log_audit(
    db: AsyncSession,
    *,
    actor: User,
    action: str,
    entity_type: str,
    entity_id: uuid.UUID,
    diff: dict,
) -> None:
    db.add(
        AuditLog(
            actor_user_id=actor.id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            diff_json=diff,
        )
    )


@router.post("/universities", status_code=status.HTTP_201_CREATED)
async def create_university(
    payload: AdminCreateUniversity,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    univ = University(
        code=payload.code.upper().strip(),
        name_ar=payload.name_ar.strip(),
        name_en=payload.name_en.strip(),
        normalized_name=normalize_text(f"{payload.name_ar} {payload.name_en}"),
        country=payload.country.strip(),
        official_website=payload.official_website,
        is_demo=payload.is_demo,
    )
    db.add(univ)
    await db.flush()
    await _log_audit(
        db, actor=admin, action="create", entity_type="university", entity_id=univ.id, diff={"code": univ.code}
    )
    await db.commit()
    await db.refresh(univ)
    return univ


@router.post("/majors", status_code=status.HTTP_201_CREATED)
async def create_major(
    payload: AdminCreateMajor,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    major = Major(
        slug=payload.slug.strip(),
        name_ar=payload.name_ar.strip(),
        name_en=payload.name_en.strip(),
        normalized_name=normalize_text(f"{payload.name_ar} {payload.name_en}"),
        description_ar=payload.description_ar.strip(),
        is_demo=payload.is_demo,
    )
    db.add(major)
    await db.flush()
    await _log_audit(
        db, actor=admin, action="create", entity_type="major", entity_id=major.id, diff={"slug": major.slug}
    )
    await db.commit()
    await db.refresh(major)
    return major


@router.post("/courses", status_code=status.HTTP_201_CREATED)
async def create_course(
    payload: AdminCreateCourse,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    course = Course(
        university_id=payload.university_id,
        code=payload.code.strip().upper(),
        normalized_code=normalize_course_code(payload.code),
        title_ar=payload.title_ar.strip(),
        title_en=payload.title_en.strip() if payload.title_en else None,
        normalized_title=normalize_text(f"{payload.title_ar} {payload.title_en or ''}"),
        description_ar=payload.description_ar,
        credit_hours=payload.credit_hours,
        theory_hours=payload.theory_hours,
        practical_hours=payload.practical_hours,
        level=payload.level,
        is_demo=payload.is_demo,
    )
    db.add(course)
    await db.flush()
    await _log_audit(
        db, actor=admin, action="create", entity_type="course", entity_id=course.id, diff={"code": course.code}
    )
    await db.commit()
    await db.refresh(course)
    return course


@router.get("/courses")
async def list_all_courses(_admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Course).order_by(Course.code))).scalars().all()
    return rows


@router.post("/courses/{course_id}/learning-outcomes", status_code=status.HTTP_201_CREATED)
async def add_learning_outcome(
    course_id: uuid.UUID,
    payload: AdminCreateLearningOutcome,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    course = await db.get(Course, course_id)
    if not course:
        raise AtharError(status_code=404, code="COURSE_NOT_FOUND", message_ar="المقرر غير موجود.")
    lo = LearningOutcome(
        course_id=course_id,
        code=payload.code.strip().upper(),
        description_ar=payload.description_ar.strip(),
        bloom_level=payload.bloom_level,
        outcome_domain=payload.outcome_domain,
    )
    db.add(lo)
    await db.flush()
    await _log_audit(
        db, actor=admin, action="create", entity_type="learning_outcome", entity_id=lo.id, diff={"course_id": str(course_id)}
    )
    await db.commit()
    await db.refresh(lo)
    return lo


@router.get("/reference-plans", response_model=list[ReferencePlanSummaryOut])
async def list_all_reference_plans_admin(
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    rows = (await db.execute(select(ReferencePlan).order_by(ReferencePlan.created_at.desc()))).scalars().all()
    return rows


@router.post("/reference-plans", response_model=ReferencePlanSummaryOut, status_code=status.HTTP_201_CREATED)
async def create_reference_plan(
    payload: AdminCreateReferencePlan,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    if payload.mandatory_credits_required + payload.elective_credits_required != payload.total_credits:
        raise AtharError(
            status_code=422,
            code="INVALID_CREDIT_BREAKDOWN",
            message_ar="مجموع الساعات الإجبارية والاختيارية يجب أن يساوي إجمالي ساعات الخطة.",
        )
    if payload.plan_scope == "university_specific" and not payload.university_id:
        raise AtharError(
            status_code=422,
            code="UNIVERSITY_REQUIRED",
            message_ar="يجب تحديد الجامعة للخطط الخاصة بجامعة معينة.",
        )
    if not payload.source_url and not payload.source_document_ref:
        raise AtharError(
            status_code=422,
            code="PROVENANCE_REQUIRED",
            message_ar="يجب توفير رابط المصدر أو مرجع الوثيقة الرسمية للخطة المرجعية.",
        )

    plan = ReferencePlan(
        major_id=payload.major_id,
        university_id=payload.university_id,
        plan_scope=payload.plan_scope,
        university_name_display=payload.university_name_display.strip(),
        title_ar=payload.title_ar.strip(),
        version=payload.version.strip(),
        total_credits=payload.total_credits,
        mandatory_credits_required=payload.mandatory_credits_required,
        elective_credits_required=payload.elective_credits_required,
        source_title=payload.source_title.strip(),
        source_url=payload.source_url,
        source_document_ref=payload.source_document_ref,
        academic_year=payload.academic_year.strip(),
        collected_at=payload.collected_at,
        collected_by_user_id=admin.id,
        verification_status="draft",
        is_published=False,
        is_demo=payload.is_demo,
    )
    db.add(plan)
    await db.flush()
    await _log_audit(
        db, actor=admin, action="create", entity_type="reference_plan", entity_id=plan.id, diff={"status": "draft"}
    )
    await db.commit()
    await db.refresh(plan)
    return plan


@router.post("/reference-plans/{plan_id}/courses", status_code=status.HTTP_201_CREATED)
async def attach_course_to_reference_plan(
    plan_id: uuid.UUID,
    payload: AdminAttachCourseToPlan,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    plan = await db.get(ReferencePlan, plan_id)
    if not plan:
        raise AtharError(status_code=404, code="PLAN_NOT_FOUND", message_ar="الخطة المرجعية غير موجودة.")
    course = await db.get(Course, payload.course_id)
    if not course:
        raise AtharError(status_code=404, code="COURSE_NOT_FOUND", message_ar="المقرر غير موجود.")

    link = ReferencePlanCourse(
        reference_plan_id=plan_id,
        course_id=payload.course_id,
        requirement_type=payload.requirement_type,
        recommended_semester=payload.recommended_semester,
        elective_group_code=payload.elective_group_code,
    )
    db.add(link)
    await db.flush()
    await _log_audit(
        db,
        actor=admin,
        action="attach_course",
        entity_type="reference_plan",
        entity_id=plan_id,
        diff={"course_id": str(payload.course_id), "requirement_type": payload.requirement_type},
    )
    await db.commit()
    await db.refresh(link)
    return link


@router.post("/reference-plans/{plan_id}/verify", response_model=ReferencePlanSummaryOut)
async def verify_reference_plan(
    plan_id: uuid.UUID,
    payload: AdminVerifyPlanRequest,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    plan = await db.get(ReferencePlan, plan_id)
    if not plan:
        raise AtharError(status_code=404, code="PLAN_NOT_FOUND", message_ar="الخطة المرجعية غير موجودة.")
    if not (plan.source_url or plan.source_document_ref) or not plan.academic_year or not plan.collected_at:
        raise AtharError(
            status_code=422,
            code="INCOMPLETE_PROVENANCE",
            message_ar="لا يمكن اعتماد خطة بدون توثيق المصدر والسنة الأكاديمية وتاريخ جمع البيانات.",
        )

    plan.verification_status = "verified"
    plan.reviewed_by_user_id = admin.id
    plan.reviewed_at = datetime.now(timezone.utc)
    plan.review_notes = payload.review_notes
    await _log_audit(
        db, actor=admin, action="verify", entity_type="reference_plan", entity_id=plan.id, diff={"status": "verified"}
    )
    await db.commit()
    await db.refresh(plan)
    return plan


@router.post("/reference-plans/{plan_id}/publish", response_model=ReferencePlanSummaryOut)
async def publish_reference_plan(
    plan_id: uuid.UUID,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    plan = await db.get(ReferencePlan, plan_id)
    if not plan:
        raise AtharError(status_code=404, code="PLAN_NOT_FOUND", message_ar="الخطة المرجعية غير موجودة.")
    if plan.verification_status != "verified" or not plan.reviewed_by_user_id or not plan.reviewed_at:
        raise AtharError(
            status_code=422,
            code="UNVERIFIED_PLAN_CANNOT_PUBLISH",
            message_ar="يُمنع نشر خطة مرجعية قبل مراجعتها واعتماد موثوقيتها رسميًا.",
        )

    plan.is_published = True
    await _log_audit(
        db, actor=admin, action="publish", entity_type="reference_plan", entity_id=plan.id, diff={"is_published": True}
    )
    await db.commit()
    await db.refresh(plan)
    return plan


class AdminCreateSkill(BaseModel):
    slug: str = Field(pattern=r"^[a-z0-9-]+$")
    name_ar: str
    name_en: str
    category: Literal[
        "core_computing", "software", "networking", "security", "data", "cloud", "professional"
    ]
    description_ar: str


@router.post("/skills", status_code=status.HTTP_201_CREATED)
async def create_skill(
    payload: AdminCreateSkill,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    skill = Skill(
        slug=payload.slug,
        name_ar=payload.name_ar,
        name_en=payload.name_en,
        normalized_name=normalize_text(f"{payload.name_ar} {payload.name_en}"),
        category=payload.category,
        description_ar=payload.description_ar,
    )
    db.add(skill)
    await db.flush()
    await _log_audit(
        db, actor=admin, action="create", entity_type="skill", entity_id=skill.id, diff={"slug": skill.slug}
    )
    await db.commit()
    await db.refresh(skill)
    return skill


class AdminMapCourseSkill(BaseModel):
    course_id: uuid.UUID
    skill_id: uuid.UUID
    curriculum_coverage_type: Literal["theoretical_only", "practical_only", "both"]
    coverage_depth: Literal["introductory", "intermediate", "advanced"]
    evidence_note: str


@router.post("/course-skill-mappings", status_code=status.HTTP_201_CREATED)
async def map_course_to_skill(
    payload: AdminMapCourseSkill,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    mapping = CourseSkillMapping(**payload.model_dump())
    db.add(mapping)
    await db.flush()
    await _log_audit(
        db,
        actor=admin,
        action="create",
        entity_type="course_skill_mapping",
        entity_id=mapping.id,
        diff={"course_id": str(payload.course_id), "skill_id": str(payload.skill_id)},
    )
    await db.commit()
    await db.refresh(mapping)
    return mapping


class AdminReviewPracticalEvidence(BaseModel):
    verification_status: Literal["verified", "rejected"]
    evaluation_score: Decimal | None = Field(default=None, ge=0, le=100)
    verifier_notes: str = Field(min_length=3)


@router.get("/practical-evidences")
async def list_pending_practical_evidences(
    status_filter: str = Query(default="pending_review"),
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(StudentPracticalEvidence).where(
        StudentPracticalEvidence.verification_status == status_filter
    )
    return list((await db.execute(stmt)).scalars().all())


@router.patch("/practical-evidences/{evidence_id}/review")
async def review_practical_evidence(
    evidence_id: uuid.UUID,
    payload: AdminReviewPracticalEvidence,
    admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    ev = await db.get(StudentPracticalEvidence, evidence_id)
    if not ev:
        raise AtharError(status_code=404, code="EVIDENCE_NOT_FOUND", message_ar="الإثبات العملي غير موجود.")

    ev.verification_status = payload.verification_status
    ev.evaluation_score = payload.evaluation_score
    ev.verifier_notes = payload.verifier_notes
    ev.verified_by_user_id = admin.id
    ev.verified_at = datetime.now(timezone.utc)
    await _log_audit(
        db,
        actor=admin,
        action=f"review_{payload.verification_status}",
        entity_type="student_practical_evidence",
        entity_id=ev.id,
        diff={"score": str(payload.evaluation_score) if payload.evaluation_score is not None else None},
    )
    await db.commit()
    await db.refresh(ev)
    return ev


@router.get("/audit-logs")
async def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: User = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).limit(limit)
    return list((await db.execute(stmt)).scalars().all())
