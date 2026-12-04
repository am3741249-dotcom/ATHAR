import json
import uuid
from dataclasses import dataclass, field
from typing import Literal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AtharError
from app.modules.analysis.models import AnalysisReport
from app.modules.auth.models import User
from app.modules.catalog.models import (
    Course,
    Major,
    ReferencePlan,
    ReferencePlanCourse,
)
from app.modules.mastery.models import StudentPracticalEvidence
from app.modules.plans.models import UploadedPlan
from app.modules.skills_careers.models import (
    CareerPath,
    CareerPathSkill,
    CourseSkillMapping,
    LearningResource,
    Skill,
    SkillResource,
)
from app.modules.ai.schemas import (
    AIContextScopeIn,
    AIContextSummaryOut,
    AISourceCitation,
    SkillGapBreakdownOut,
    SkillGapItemOut,
)


@dataclass
class AcademicContextBundle:
    context_json: str
    summary: AIContextSummaryOut
    citations: list[AISourceCitation] = field(default_factory=list)
    grounding_mode: Literal["athar_data", "mixed", "general_guidance"] = "general_guidance"
    skill_gap_breakdown: SkillGapBreakdownOut | None = None


async def _resolve_major(db: AsyncSession, raw_ref: str | None) -> Major | None:
    if not raw_ref or not raw_ref.strip():
        return None
    cleaned = raw_ref.strip()
    major = (
        await db.execute(select(Major).where(Major.slug == cleaned, Major.is_active.is_(True)))
    ).scalar_one_or_none()
    if major:
        return major
    try:
        uid = uuid.UUID(cleaned)
    except ValueError:
        return None
    return (
        await db.execute(select(Major).where(Major.id == uid, Major.is_active.is_(True)))
    ).scalar_one_or_none()


async def _resolve_career_path(db: AsyncSession, raw_ref: str | None) -> CareerPath | None:
    if not raw_ref or not raw_ref.strip():
        return None
    cleaned = raw_ref.strip()
    stmt = (
        select(CareerPath)
        .options(selectinload(CareerPath.path_skills).selectinload(CareerPathSkill.skill))
        .where(CareerPath.slug == cleaned, CareerPath.is_active.is_(True))
    )
    cp = (await db.execute(stmt)).scalar_one_or_none()
    if cp:
        return cp
    try:
        uid = uuid.UUID(cleaned)
    except ValueError:
        return None
    stmt_uid = (
        select(CareerPath)
        .options(selectinload(CareerPath.path_skills).selectinload(CareerPathSkill.skill))
        .where(CareerPath.id == uid, CareerPath.is_active.is_(True))
    )
    return (await db.execute(stmt_uid)).scalar_one_or_none()


async def build_academic_context(
    db: AsyncSession,
    *,
    current_user: User,
    scope: AIContextScopeIn,
    compute_skill_gap: bool = False,
) -> AcademicContextBundle:
    """Collect minimal, privacy-scrubbed, authorization-enforced ATHAR academic context."""
    citations: list[AISourceCitation] = []
    seen_citations: set[tuple[str, str]] = set()

    def add_citation(c: AISourceCitation) -> None:
        key = (c.entity_type, f"{c.id or ''}:{c.label}")
        if key not in seen_citations:
            seen_citations.add(key)
            citations.append(c)

    include_personal = bool(scope.use_personal_context and scope.personal_context_consent)

    # 1. Personal Student Records (only when consented, strictly owned by current_user.id, zero PII)
    selected_plan: UploadedPlan | None = None
    all_student_reports: list[AnalysisReport] = []
    student_evidences: list[StudentPracticalEvidence] = []

    if include_personal:
        if scope.uploaded_plan_id is not None:
            selected_plan = (
                await db.execute(
                    select(UploadedPlan)
                    .options(selectinload(UploadedPlan.extracted_courses))
                    .where(
                        UploadedPlan.id == scope.uploaded_plan_id,
                        UploadedPlan.student_id == current_user.id,
                    )
                )
            ).scalar_one_or_none()
            if not selected_plan:
                raise AtharError(
                    status_code=404,
                    code="PLAN_NOT_FOUND",
                    message_ar="الخطة الدراسية المطلوبة غير موجودة.",
                )
        else:
            selected_plan = (
                await db.execute(
                    select(UploadedPlan)
                    .options(selectinload(UploadedPlan.extracted_courses))
                    .where(UploadedPlan.student_id == current_user.id)
                    .order_by(UploadedPlan.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()

        all_student_reports = list(
            (
                await db.execute(
                    select(AnalysisReport)
                    .where(AnalysisReport.student_id == current_user.id)
                    .order_by(AnalysisReport.created_at.desc())
                    .limit(3)
                )
            )
            .scalars()
            .all()
        )

        student_evidences = list(
            (
                await db.execute(
                    select(StudentPracticalEvidence).where(
                        StudentPracticalEvidence.student_id == current_user.id
                    )
                )
            )
            .scalars()
            .all()
        )

    # 2. Resolve Major (explicit scope -> uploaded plan major -> student profile major)
    major = await _resolve_major(db, scope.major_slug_or_id)
    if not major and selected_plan is not None:
        major = (
            await db.execute(
                select(Major).where(Major.id == selected_plan.major_id, Major.is_active.is_(True))
            )
        ).scalar_one_or_none()
    if not major and include_personal and current_user.profile and current_user.profile.major_id:
        major = (
            await db.execute(
                select(Major).where(
                    Major.id == current_user.profile.major_id, Major.is_active.is_(True)
                )
            )
        ).scalar_one_or_none()

    # Enforce same-major reference plan rule if uploaded plan exists
    ref_plan_major_id: uuid.UUID | None = None
    if selected_plan is not None:
        ref_plan_major_id = selected_plan.major_id
    elif major is not None:
        ref_plan_major_id = major.id

    # 3. Resolve Career Path (explicit scope -> student profile target)
    career_path = await _resolve_career_path(db, scope.career_path_slug_or_id)
    if (
        not career_path
        and include_personal
        and current_user.profile
        and current_user.profile.target_career_path_id
    ):
        career_path = await _resolve_career_path(
            db, str(current_user.profile.target_career_path_id)
        )

    # 4. Catalog Data (Reference Plans, Courses, Skills, Resources)
    ref_plans: list[ReferencePlan] = []
    courses_payload: list[dict[str, object]] = []
    catalog_skills_by_id: dict[uuid.UUID, Skill] = {}

    if ref_plan_major_id is not None:
        ref_plans = list(
            (
                await db.execute(
                    select(ReferencePlan)
                    .options(
                        selectinload(ReferencePlan.plan_courses)
                        .selectinload(ReferencePlanCourse.course)
                        .selectinload(Course.learning_outcomes)
                    )
                    .where(
                        ReferencePlan.major_id == ref_plan_major_id,
                        ReferencePlan.is_published.is_(True),
                        ReferencePlan.verification_status == "verified",
                    )
                    .order_by(ReferencePlan.created_at.desc())
                    .limit(2)
                )
            )
            .scalars()
            .all()
        )

    if major is not None:
        add_citation(
            AISourceCitation(
                entity_type="major",
                id=str(major.id),
                label=major.name_ar,
                route=f"/majors/{major.slug}",
            )
        )

    seen_course_ids: set[uuid.UUID] = set()
    for rp in ref_plans:
        for rpc in rp.plan_courses[:30]:
            c = rpc.course
            if c.id in seen_course_ids:
                continue
            seen_course_ids.add(c.id)
            courses_payload.append(
                {
                    "code": c.code,
                    "title_ar": c.title_ar,
                    "title_en": c.title_en,
                    "credit_hours": str(c.credit_hours),
                    "theory_hours": str(c.theory_hours),
                    "practical_hours": str(c.practical_hours),
                    "requirement_type": rpc.requirement_type,
                    "semester": rpc.recommended_semester,
                    "outcomes": [lo.description_ar for lo in (c.learning_outcomes or [])[:4]],
                }
            )
            add_citation(
                AISourceCitation(
                    entity_type="course",
                    id=str(c.id),
                    label=f"مقرر {c.code}: {c.title_ar}",
                    route=f"/majors/{major.slug}" if major else None,
                )
            )

    if seen_course_ids:
        course_skill_ids = list(
            {
                row
                for row in (
                    await db.execute(
                        select(CourseSkillMapping.skill_id).where(
                            CourseSkillMapping.course_id.in_(list(seen_course_ids))
                        )
                    )
                )
                .scalars()
                .all()
            }
        )
        if course_skill_ids:
            course_skills = (
                await db.execute(
                    select(Skill).where(
                        Skill.id.in_(course_skill_ids), Skill.is_active.is_(True)
                    )
                )
            ).scalars().all()
            for sk in course_skills:
                catalog_skills_by_id[sk.id] = sk

    if career_path is not None:
        add_citation(
            AISourceCitation(
                entity_type="career_path",
                id=str(career_path.id),
                label=career_path.title_ar,
                route=f"/career-paths/{career_path.slug}",
            )
        )
        for ps in career_path.path_skills:
            if ps.skill and ps.skill.is_active:
                catalog_skills_by_id[ps.skill.id] = ps.skill

    # Fetch major career paths if no explicit career path selected
    major_career_paths: list[CareerPath] = []
    if major is not None:
        major_career_paths = list(
            (
                await db.execute(
                    select(CareerPath).where(
                        CareerPath.major_id == major.id, CareerPath.is_active.is_(True)
                    )
                )
            )
            .scalars()
            .all()
        )
        for mcp in major_career_paths[:5]:
            add_citation(
                AISourceCitation(
                    entity_type="career_path",
                    id=str(mcp.id),
                    label=mcp.title_ar,
                    route=f"/career-paths/{mcp.slug}",
                )
            )

    # Fetch learning resources linked to relevant skills (or general active resources if none)
    relevant_skill_ids = list(catalog_skills_by_id.keys())
    resources_payload: list[dict[str, object]] = []
    resource_citations: list[AISourceCitation] = []

    if relevant_skill_ids:
        links = (
            await db.execute(
                select(SkillResource).where(SkillResource.skill_id.in_(relevant_skill_ids))
            )
        ).scalars().all()
        res_ids = list({lk.learning_resource_id for lk in links})
        if res_ids:
            resources = (
                await db.execute(
                    select(LearningResource)
                    .where(LearningResource.id.in_(res_ids), LearningResource.is_active.is_(True))
                    .limit(10)
                )
            ).scalars().all()
            for r in resources:
                resources_payload.append(
                    {
                        "title_ar": r.title_ar,
                        "provider": r.provider,
                        "type": r.resource_type,
                        "is_free": r.is_free,
                        "url": r.url,
                    }
                )
                cit = AISourceCitation(
                    entity_type="learning_resource",
                    id=str(r.id),
                    label=f"{r.title_ar} ({r.provider})",
                    route=r.url,
                )
                resource_citations.append(cit)
                add_citation(cit)

    # 5. Deterministic Skill Gap Breakdown (when career_path is known)
    skill_gap_breakdown: SkillGapBreakdownOut | None = None
    verified_evidences_by_skill: dict[uuid.UUID, str] = {}
    for ev in student_evidences:
        prev = verified_evidences_by_skill.get(ev.skill_id)
        if ev.verification_status == "verified":
            verified_evidences_by_skill[ev.skill_id] = "verified_evidence"
        elif ev.verification_status == "pending_review" and prev != "verified_evidence":
            verified_evidences_by_skill[ev.skill_id] = "pending_review"

    if career_path is not None and (compute_skill_gap or career_path.path_skills):
        evidenced_items: list[SkillGapItemOut] = []
        pending_items: list[SkillGapItemOut] = []
        missing_items: list[SkillGapItemOut] = []

        for ps in career_path.path_skills:
            if not ps.skill:
                continue
            status_val = verified_evidences_by_skill.get(ps.skill_id, "missing_or_unverified")
            item = SkillGapItemOut(
                skill_id=str(ps.skill.id),
                name_ar=ps.skill.name_ar,
                name_en=ps.skill.name_en,
                priority=ps.priority,
                status=status_val,  # type: ignore[arg-type]
                requires_practical_mastery=ps.requires_practical_mastery,
            )
            if status_val == "verified_evidence":
                evidenced_items.append(item)
            elif status_val == "pending_review":
                pending_items.append(item)
            else:
                missing_items.append(item)

        if compute_skill_gap or evidenced_items or pending_items or missing_items:
            skill_gap_breakdown = SkillGapBreakdownOut(
                career_path_title_ar=career_path.title_ar,
                evidenced_skills=evidenced_items,
                pending_skills=pending_items,
                missing_or_unverified_skills=missing_items,
                recommended_resources=resource_citations[:6],
            )

    # 6. Personal Extracted Courses & Reports (scrubbed of PII)
    verified_courses_out: list[dict[str, object]] = []
    unverified_courses_out: list[dict[str, object]] = []

    if selected_plan is not None:
        add_citation(
            AISourceCitation(
                entity_type="plan",
                id=str(selected_plan.id),
                label=f"خطتك الدراسية ({selected_plan.original_filename})",
                route="/study-plan",
            )
        )
        for ec in selected_plan.extracted_courses[:45]:
            entry = {
                "code": ec.raw_code,
                "title": ec.raw_title,
                "credits": str(ec.raw_credits) if ec.raw_credits is not None else None,
                "status": ec.raw_status,
            }
            if ec.student_verified:
                verified_courses_out.append(entry)
            else:
                unverified_courses_out.append(entry)

    reports_out: list[dict[str, object]] = []
    for rep in all_student_reports:
        reports_out.append(
            {
                "status": rep.status,
                "alignment_computable": rep.alignment_computable,
                "plan_alignment_score": str(rep.plan_alignment_score)
                if rep.plan_alignment_score is not None
                else None,
                "theoretical_coverage_score": str(rep.theoretical_coverage_score)
                if rep.theoretical_coverage_score is not None
                else None,
                "practical_curriculum_score": str(rep.practical_curriculum_score)
                if rep.practical_curriculum_score is not None
                else None,
                "individual_mastery_score": str(rep.individual_mastery_score)
                if rep.individual_mastery_score is not None
                else None,
                "summary_ar": rep.summary_ar,
            }
        )
        add_citation(
            AISourceCitation(
                entity_type="report",
                id=str(rep.id),
                label=f"تقرير تحليل ({rep.status})",
                route=f"/reports/{rep.id}",
            )
        )

    evidenced_count = sum(1 for ev in student_evidences if ev.verification_status == "verified")

    # Assemble minimal anonymized context object
    context_obj: dict[str, object] = {
        "major": {
            "slug": major.slug,
            "name_ar": major.name_ar,
            "name_en": major.name_en,
            "description_ar": major.description_ar,
            "is_demo_data": major.is_demo,
        }
        if major
        else None,
        "has_verified_reference_plan": len(ref_plans) > 0,
        "reference_plans": [
            {
                "title_ar": rp.title_ar,
                "academic_year": rp.academic_year,
                "total_credits": rp.total_credits,
                "mandatory_credits": rp.mandatory_credits_required,
                "elective_credits": rp.elective_credits_required,
                "is_demo": rp.is_demo,
            }
            for rp in ref_plans
        ],
        "reference_courses": courses_payload,
        "career_paths_for_major": [
            {"slug": cp.slug, "title_ar": cp.title_ar, "title_en": cp.title_en}
            for cp in major_career_paths
        ],
        "selected_career_path": {
            "slug": career_path.slug,
            "title_ar": career_path.title_ar,
            "title_en": career_path.title_en,
            "description_ar": career_path.description_ar,
            "required_skills": [
                {
                    "name_ar": ps.skill.name_ar,
                    "name_en": ps.skill.name_en,
                    "priority": ps.priority,
                    "requires_practical_mastery": ps.requires_practical_mastery,
                    "required_rubric_level": ps.required_rubric_level,
                }
                for ps in career_path.path_skills
                if ps.skill
            ],
        }
        if career_path
        else None,
        "learning_resources": resources_payload,
        "student_academic_context_included": include_personal,
    }

    if include_personal:
        context_obj["student_verified_courses"] = verified_courses_out
        context_obj["student_unverified_extracted_courses"] = unverified_courses_out
        context_obj["student_verified_practical_evidences_count"] = evidenced_count
        context_obj["student_analysis_reports"] = reports_out

    has_verified_plan = len(ref_plans) > 0
    has_any_athar_data = bool(
        ref_plans
        or courses_payload
        or career_path
        or major_career_paths
        or verified_courses_out
        or unverified_courses_out
        or reports_out
    )

    if has_verified_plan or (career_path is not None and bool(career_path.path_skills)):
        grounding_mode: Literal["athar_data", "mixed", "general_guidance"] = (
            "athar_data" if major is None or has_verified_plan else "mixed"
        )
    elif has_any_athar_data or major is not None:
        grounding_mode = "mixed"
    else:
        grounding_mode = "general_guidance"

    summary = AIContextSummaryOut(
        major_name_ar=major.name_ar if major else None,
        major_slug=major.slug if major else None,
        career_path_title_ar=career_path.title_ar if career_path else None,
        career_path_slug=career_path.slug if career_path else None,
        has_verified_reference_plan=has_verified_plan,
        included_personal_context=include_personal,
        verified_courses_count=len(verified_courses_out),
        unverified_courses_count=len(unverified_courses_out),
        evidenced_skills_count=evidenced_count,
        reports_count=len(reports_out),
    )

    return AcademicContextBundle(
        context_json=json.dumps(context_obj, ensure_ascii=False),
        summary=summary,
        citations=citations,
        grounding_mode=grounding_mode,
        skill_gap_breakdown=skill_gap_breakdown,
    )
