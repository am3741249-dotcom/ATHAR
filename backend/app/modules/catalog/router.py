import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AtharError
from app.db.session import get_db
from app.modules.catalog.models import (
    Course,
    Major,
    ReferencePlan,
    ReferencePlanCourse,
    University,
)
from app.modules.catalog.schemas import (
    CareerPathBriefOut,
    CourseOut,
    LearningOutcomeOut,
    MajorDetailOut,
    MajorOut,
    ReferencePlanCourseOut,
    ReferencePlanDetailOut,
    ReferencePlanSummaryOut,
    SkillBriefOut,
    UniversityOut,
)
from app.modules.skills_careers.models import CareerPath, CourseSkillMapping, Skill

router = APIRouter(tags=["catalog"])


def _course_to_out(course: Course) -> CourseOut:
    return CourseOut(
        id=course.id,
        university_id=course.university_id,
        code=course.code,
        title_ar=course.title_ar,
        title_en=course.title_en,
        description_ar=course.description_ar,
        credit_hours=course.credit_hours,
        theory_hours=course.theory_hours,
        practical_hours=course.practical_hours,
        level=course.level,
        is_demo=course.is_demo,
        learning_outcomes=[
            LearningOutcomeOut(
                id=lo.id,
                code=lo.code,
                description_ar=lo.description_ar,
                bloom_level=lo.bloom_level,
                outcome_domain=lo.outcome_domain,
            )
            for lo in (course.learning_outcomes or [])
        ],
    )


def _plan_to_summary(plan: ReferencePlan) -> ReferencePlanSummaryOut:
    return ReferencePlanSummaryOut(
        id=plan.id,
        major_id=plan.major_id,
        university_id=plan.university_id,
        plan_scope=plan.plan_scope,
        university_name_display=plan.university_name_display,
        title_ar=plan.title_ar,
        version=plan.version,
        total_credits=plan.total_credits,
        mandatory_credits_required=plan.mandatory_credits_required,
        elective_credits_required=plan.elective_credits_required,
        source_title=plan.source_title,
        source_url=plan.source_url,
        source_document_ref=plan.source_document_ref,
        academic_year=plan.academic_year,
        collected_at=plan.collected_at,
        verification_status=plan.verification_status,
        reviewed_at=plan.reviewed_at,
        is_published=plan.is_published,
        is_demo=plan.is_demo,
    )


@router.get("/universities", response_model=list[UniversityOut])
async def list_universities(db: AsyncSession = Depends(get_db)):
    stmt = select(University).where(University.is_active.is_(True)).order_by(University.name_ar)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        UniversityOut(
            id=u.id,
            code=u.code,
            name_ar=u.name_ar,
            name_en=u.name_en,
            country=u.country,
            official_website=u.official_website,
            is_demo=u.is_demo,
            is_active=u.is_active,
        )
        for u in rows
    ]


@router.get("/majors", response_model=list[MajorOut])
async def list_majors(db: AsyncSession = Depends(get_db)):
    stmt = select(Major).where(Major.is_active.is_(True)).order_by(Major.name_ar)
    rows = (await db.execute(stmt)).scalars().all()
    return [
        MajorOut(
            id=m.id,
            slug=m.slug,
            name_ar=m.name_ar,
            name_en=m.name_en,
            description_ar=m.description_ar,
            is_demo=m.is_demo,
            is_active=m.is_active,
        )
        for m in rows
    ]


@router.get("/majors/{slug}", response_model=MajorDetailOut)
async def get_major_detail(slug: str, db: AsyncSession = Depends(get_db)):
    major = (
        await db.execute(select(Major).where(Major.slug == slug, Major.is_active.is_(True)))
    ).scalar_one_or_none()
    if not major:
        try:
            major_uuid = uuid.UUID(slug)
        except ValueError:
            major_uuid = None
        if major_uuid is not None:
            major = (
                await db.execute(
                    select(Major).where(Major.id == major_uuid, Major.is_active.is_(True))
                )
            ).scalar_one_or_none()
    if not major:
        raise AtharError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="MAJOR_NOT_FOUND",
            message_ar="التخصص المطلوب غير موجود.",
        )

    plans_stmt = (
        select(ReferencePlan)
        .where(
            ReferencePlan.major_id == major.id,
            ReferencePlan.is_published.is_(True),
            ReferencePlan.verification_status == "verified",
        )
        .order_by(ReferencePlan.created_at.desc())
    )
    plans = (await db.execute(plans_stmt)).scalars().all()

    paths_stmt = select(CareerPath).where(
        CareerPath.major_id == major.id, CareerPath.is_active.is_(True)
    )
    paths = (await db.execute(paths_stmt)).scalars().all()

    course_ids: list[uuid.UUID] = []
    if plans:
        rpc_stmt = select(ReferencePlanCourse.course_id).where(
            ReferencePlanCourse.reference_plan_id.in_([p.id for p in plans])
        )
        course_ids = list({row for row in (await db.execute(rpc_stmt)).scalars().all()})

    courses: list[Course] = []
    skills: list[Skill] = []
    if course_ids:
        courses_stmt = (
            select(Course)
            .options(selectinload(Course.learning_outcomes))
            .where(Course.id.in_(course_ids))
            .order_by(Course.level, Course.code)
        )
        courses = list((await db.execute(courses_stmt)).scalars().all())

        skill_ids_stmt = select(CourseSkillMapping.skill_id).where(
            CourseSkillMapping.course_id.in_(course_ids)
        )
        skill_ids = list({row for row in (await db.execute(skill_ids_stmt)).scalars().all()})
        if skill_ids:
            skills_stmt = select(Skill).where(Skill.id.in_(skill_ids), Skill.is_active.is_(True))
            skills = list((await db.execute(skills_stmt)).scalars().all())

    return MajorDetailOut(
        major=MajorOut(
            id=major.id,
            slug=major.slug,
            name_ar=major.name_ar,
            name_en=major.name_en,
            description_ar=major.description_ar,
            is_demo=major.is_demo,
            is_active=major.is_active,
        ),
        reference_plans=[_plan_to_summary(p) for p in plans],
        career_paths=[
            CareerPathBriefOut(
                id=cp.id,
                slug=cp.slug,
                title_ar=cp.title_ar,
                title_en=cp.title_en,
                description_ar=cp.description_ar,
                is_demo=cp.is_demo,
            )
            for cp in paths
        ],
        featured_courses=[_course_to_out(c) for c in courses],
        featured_skills=[
            SkillBriefOut(
                id=s.id,
                slug=s.slug,
                name_ar=s.name_ar,
                name_en=s.name_en,
                category=s.category,
                description_ar=s.description_ar,
            )
            for s in skills
        ],
    )


@router.get("/reference-plans", response_model=list[ReferencePlanSummaryOut])
async def list_published_reference_plans(
    major_id: uuid.UUID | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(ReferencePlan).where(
        ReferencePlan.is_published.is_(True),
        ReferencePlan.verification_status == "verified",
    )
    if major_id:
        stmt = stmt.where(ReferencePlan.major_id == major_id)
    rows = (await db.execute(stmt.order_by(ReferencePlan.created_at.desc()))).scalars().all()
    return [_plan_to_summary(p) for p in rows]


@router.get("/reference-plans/{plan_id}", response_model=ReferencePlanDetailOut)
async def get_published_reference_plan(plan_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    stmt = (
        select(ReferencePlan)
        .options(
            selectinload(ReferencePlan.plan_courses)
            .selectinload(ReferencePlanCourse.course)
            .selectinload(Course.learning_outcomes)
        )
        .where(
            ReferencePlan.id == plan_id,
            ReferencePlan.is_published.is_(True),
            ReferencePlan.verification_status == "verified",
        )
    )
    plan = (await db.execute(stmt)).scalar_one_or_none()
    if not plan:
        raise AtharError(
            status_code=status.HTTP_404_NOT_FOUND,
            code="REFERENCE_PLAN_NOT_FOUND",
            message_ar="الخطة المرجعية غير موجودة أو غير منشورة.",
        )

    summary = _plan_to_summary(plan)
    return ReferencePlanDetailOut(
        **summary.model_dump(),
        courses=[
            ReferencePlanCourseOut(
                id=rpc.id,
                requirement_type=rpc.requirement_type,
                recommended_semester=rpc.recommended_semester,
                elective_group_code=rpc.elective_group_code,
                course=_course_to_out(rpc.course),
            )
            for rpc in plan.plan_courses
        ],
    )
