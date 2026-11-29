import uuid
from datetime import datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import AtharError
from app.db.session import get_db
from app.modules.analysis.engine import run_deterministic_analysis
from app.modules.analysis.models import (
    AnalysisReport,
    ReportCourseComparison,
    ReportRecommendation,
    ReportSkillAssessment,
)
from app.modules.auth.dependencies import require_student
from app.modules.auth.models import User
from app.modules.catalog.models import Course, ReferencePlan, ReferencePlanCourse
from app.modules.mastery.models import StudentPracticalEvidence
from app.modules.plans.models import UploadedPlan
from app.modules.skills_careers.models import (
    CareerPath,
    CourseSkillMapping,
    LearningResource,
    Skill,
    SkillResource,
)

router = APIRouter(tags=["analysis-and-reports"])


class AnalyzePlanRequest(BaseModel):
    reference_plan_id: uuid.UUID
    career_path_id: uuid.UUID | None = None


class ReportComparisonOut(BaseModel):
    id: uuid.UUID
    extracted_course_id: uuid.UUID | None
    reference_course_id: uuid.UUID | None
    requirement_type: str | None
    match_status: str
    match_method: str
    similarity_score: Decimal | None
    credited_hours_applied: Decimal
    evidence_json: dict
    explanation_ar: str


class ReportSkillOut(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    skill_name_ar: str
    theoretical_curriculum_coverage: str
    practical_curriculum_coverage: str
    verified_individual_mastery: str
    practical_evidence_id: uuid.UUID | None
    gap_severity: str
    evidence_json: dict
    explanation_ar: str


class ReportRecommendationOut(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    learning_resource_id: uuid.UUID
    resource_title_ar: str
    resource_url: str
    resource_provider: str
    priority_rank: int
    target_gap_axis: str
    reason_ar: str


class AnalysisReportOut(BaseModel):
    id: uuid.UUID
    uploaded_plan_id: uuid.UUID
    reference_plan_id: uuid.UUID
    career_path_id: uuid.UUID | None
    status: str
    alignment_computable: bool
    insufficient_data_reason_ar: str | None
    plan_alignment_score: Decimal | None
    mandatory_alignment_score: Decimal | None
    elective_alignment_score: Decimal | None
    theoretical_coverage_score: Decimal | None
    practical_curriculum_score: Decimal | None
    individual_mastery_score: Decimal | None
    metrics_breakdown_json: dict
    summary_ar: str | None
    created_at: datetime
    course_comparisons: list[ReportComparisonOut] = []
    skill_assessments: list[ReportSkillOut] = []
    recommendations: list[ReportRecommendationOut] = []


@router.post("/plans/{plan_id}/analyze", status_code=status.HTTP_201_CREATED)
async def analyze_student_plan(
    plan_id: uuid.UUID,
    payload: AnalyzePlanRequest,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    plan = (
        await db.execute(
            select(UploadedPlan)
            .options(selectinload(UploadedPlan.extracted_courses))
            .where(UploadedPlan.id == plan_id, UploadedPlan.student_id == current_user.id)
        )
    ).scalar_one_or_none()
    if not plan:
        raise AtharError(status_code=404, code="PLAN_NOT_FOUND", message_ar="الخطة غير موجودة.")

    verified_courses = [ec for ec in plan.extracted_courses if ec.student_verified]
    if not verified_courses:
        raise AtharError(
            status_code=422,
            code="UNVERIFIED_PLAN",
            message_ar="يجب مراجعة واعتماد المقررات المستخرجة قبل تشغيل التحليل.",
        )

    ref_plan = (
        await db.execute(
            select(ReferencePlan)
            .options(selectinload(ReferencePlan.plan_courses).selectinload(ReferencePlanCourse.course))
            .where(
                ReferencePlan.id == payload.reference_plan_id,
                ReferencePlan.is_published.is_(True),
                ReferencePlan.verification_status == "verified",
            )
        )
    ).scalar_one_or_none()
    if not ref_plan:
        raise AtharError(
            status_code=404,
            code="REFERENCE_PLAN_NOT_AVAILABLE",
            message_ar="الخطة المرجعية غير موجودة أو غير موثقة للنشر.",
        )

    career_path = None
    if payload.career_path_id:
        career_path = (
            await db.execute(
                select(CareerPath)
                .options(selectinload(CareerPath.path_skills))
                .where(CareerPath.id == payload.career_path_id, CareerPath.is_active.is_(True))
            )
        ).scalar_one_or_none()
        if not career_path:
            raise AtharError(status_code=404, code="CAREER_PATH_NOT_FOUND", message_ar="المسار المهني غير موجود.")

    all_skills = {s.id: s for s in (await db.execute(select(Skill))).scalars().all()}
    csm = list((await db.execute(select(CourseSkillMapping))).scalars().all())
    evidences = list(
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
    sr_rows = (
        await db.execute(
            select(SkillResource, LearningResource).join(
                LearningResource, SkillResource.learning_resource_id == LearningResource.id
            )
        )
    ).all()

    result = run_deterministic_analysis(
        verified_courses=verified_courses,
        reference_plan=ref_plan,
        ref_plan_courses=ref_plan.plan_courses,
        career_path=career_path,
        all_skills=all_skills,
        course_skill_mappings=csm,
        student_evidences=evidences,
        skill_resources=sr_rows,
    )

    report = AnalysisReport(
        student_id=current_user.id,
        uploaded_plan_id=plan.id,
        reference_plan_id=ref_plan.id,
        career_path_id=career_path.id if career_path else None,
        status=result.status,
        alignment_computable=result.alignment_computable,
        insufficient_data_reason_ar=result.insufficient_data_reason_ar,
        plan_alignment_score=result.plan_alignment_score,
        mandatory_alignment_score=result.mandatory_alignment_score,
        elective_alignment_score=result.elective_alignment_score,
        theoretical_coverage_score=result.theoretical_coverage_score,
        practical_curriculum_score=result.practical_curriculum_score,
        individual_mastery_score=result.individual_mastery_score,
        metrics_breakdown_json=result.metrics_breakdown_json,
        summary_ar=result.summary_ar,
    )
    db.add(report)
    await db.flush()

    for comp in result.course_comparisons:
        db.add(ReportCourseComparison(report_id=report.id, **comp.__dict__))
    for sa in result.skill_assessments:
        db.add(ReportSkillAssessment(report_id=report.id, **sa.__dict__))
    for rec in result.recommendations:
        db.add(ReportRecommendation(report_id=report.id, **rec.__dict__))

    await db.commit()
    return await get_my_report(report.id, current_user, db)


@router.get("/reports")
async def list_my_reports(
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(AnalysisReport)
        .where(AnalysisReport.student_id == current_user.id)
        .order_by(AnalysisReport.created_at.desc())
    )
    rows = (await db.execute(stmt)).scalars().all()
    return [
        {
            "id": r.id,
            "uploaded_plan_id": r.uploaded_plan_id,
            "reference_plan_id": r.reference_plan_id,
            "career_path_id": r.career_path_id,
            "status": r.status,
            "alignment_computable": r.alignment_computable,
            "plan_alignment_score": r.plan_alignment_score,
            "theoretical_coverage_score": r.theoretical_coverage_score,
            "practical_curriculum_score": r.practical_curriculum_score,
            "individual_mastery_score": r.individual_mastery_score,
            "created_at": r.created_at,
        }
        for r in rows
    ]


@router.get("/reports/{report_id}", response_model=AnalysisReportOut)
async def get_my_report(
    report_id: uuid.UUID,
    current_user: User = Depends(require_student),
    db: AsyncSession = Depends(get_db),
):
    stmt = (
        select(AnalysisReport)
        .options(
            selectinload(AnalysisReport.course_comparisons),
            selectinload(AnalysisReport.skill_assessments),
            selectinload(AnalysisReport.recommendations),
        )
        .where(AnalysisReport.id == report_id, AnalysisReport.student_id == current_user.id)
    )
    report = (await db.execute(stmt)).scalar_one_or_none()
    if not report:
        raise AtharError(status_code=404, code="REPORT_NOT_FOUND", message_ar="التقرير المطلوب غير موجود.")

    skills_map = {s.id: s for s in (await db.execute(select(Skill))).scalars().all()}
    resources_map = {r.id: r for r in (await db.execute(select(LearningResource))).scalars().all()}

    return AnalysisReportOut(
        id=report.id,
        uploaded_plan_id=report.uploaded_plan_id,
        reference_plan_id=report.reference_plan_id,
        career_path_id=report.career_path_id,
        status=report.status,
        alignment_computable=report.alignment_computable,
        insufficient_data_reason_ar=report.insufficient_data_reason_ar,
        plan_alignment_score=report.plan_alignment_score,
        mandatory_alignment_score=report.mandatory_alignment_score,
        elective_alignment_score=report.elective_alignment_score,
        theoretical_coverage_score=report.theoretical_coverage_score,
        practical_curriculum_score=report.practical_curriculum_score,
        individual_mastery_score=report.individual_mastery_score,
        metrics_breakdown_json=report.metrics_breakdown_json,
        summary_ar=report.summary_ar,
        created_at=report.created_at,
        course_comparisons=[
            ReportComparisonOut(
                id=c.id,
                extracted_course_id=c.extracted_course_id,
                reference_course_id=c.reference_course_id,
                requirement_type=c.requirement_type,
                match_status=c.match_status,
                match_method=c.match_method,
                similarity_score=c.similarity_score,
                credited_hours_applied=c.credited_hours_applied,
                evidence_json=c.evidence_json,
                explanation_ar=c.explanation_ar,
            )
            for c in report.course_comparisons
        ],
        skill_assessments=[
            ReportSkillOut(
                id=sa.id,
                skill_id=sa.skill_id,
                skill_name_ar=skills_map[sa.skill_id].name_ar if sa.skill_id in skills_map else "",
                theoretical_curriculum_coverage=sa.theoretical_curriculum_coverage,
                practical_curriculum_coverage=sa.practical_curriculum_coverage,
                verified_individual_mastery=sa.verified_individual_mastery,
                practical_evidence_id=sa.practical_evidence_id,
                gap_severity=sa.gap_severity,
                evidence_json=sa.evidence_json,
                explanation_ar=sa.explanation_ar,
            )
            for sa in report.skill_assessments
        ],
        recommendations=[
            ReportRecommendationOut(
                id=rec.id,
                skill_id=rec.skill_id,
                learning_resource_id=rec.learning_resource_id,
                resource_title_ar=(
                    resources_map[rec.learning_resource_id].title_ar
                    if rec.learning_resource_id in resources_map
                    else ""
                ),
                resource_url=(
                    resources_map[rec.learning_resource_id].url
                    if rec.learning_resource_id in resources_map
                    else ""
                ),
                resource_provider=(
                    resources_map[rec.learning_resource_id].provider
                    if rec.learning_resource_id in resources_map
                    else ""
                ),
                priority_rank=rec.priority_rank,
                target_gap_axis=rec.target_gap_axis,
                reason_ar=rec.reason_ar,
            )
            for rec in sorted(report.recommendations, key=lambda r: r.priority_rank)
        ],
    )
