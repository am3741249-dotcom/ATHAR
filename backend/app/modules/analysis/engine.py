from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from difflib import SequenceMatcher
import uuid

from app.core.normalization import normalize_course_code, normalize_text
from app.modules.catalog.models import Course, ReferencePlan, ReferencePlanCourse
from app.modules.mastery.models import StudentPracticalEvidence
from app.modules.plans.models import ExtractedCourse
from app.modules.skills_careers.models import (
    CareerPath,
    CourseSkillMapping,
    LearningResource,
    Skill,
    SkillResource,
)


def _q2(val: Decimal) -> Decimal:
    return val.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


@dataclass
class ComparisonOutput:
    extracted_course_id: uuid.UUID | None
    reference_course_id: uuid.UUID | None
    requirement_type: str | None
    match_status: str
    match_method: str
    similarity_score: Decimal | None
    credited_hours_applied: Decimal
    evidence_json: dict
    explanation_ar: str


@dataclass
class SkillAssessmentOutput:
    skill_id: uuid.UUID
    theoretical_curriculum_coverage: str
    practical_curriculum_coverage: str
    verified_individual_mastery: str
    practical_evidence_id: uuid.UUID | None
    gap_severity: str
    evidence_json: dict
    explanation_ar: str


@dataclass
class RecommendationOutput:
    skill_id: uuid.UUID
    learning_resource_id: uuid.UUID
    priority_rank: int
    target_gap_axis: str
    reason_ar: str


@dataclass
class DeterministicAnalysisResult:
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
    summary_ar: str
    course_comparisons: list[ComparisonOutput]
    skill_assessments: list[SkillAssessmentOutput]
    recommendations: list[RecommendationOutput]


def _title_similarity(a: str, b: str) -> float:
    na, nb = normalize_text(a), normalize_text(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    seq = SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(na.split()), set(nb.split())
    jaccard = len(ta & tb) / len(ta | tb) if (ta | tb) else 0.0
    return max(seq, jaccard)


def run_deterministic_analysis(
    *,
    verified_courses: list[ExtractedCourse],
    reference_plan: ReferencePlan,
    ref_plan_courses: list[ReferencePlanCourse],
    career_path: CareerPath | None,
    all_skills: dict[uuid.UUID, Skill],
    course_skill_mappings: list[CourseSkillMapping],
    student_evidences: list[StudentPracticalEvidence],
    skill_resources: list[tuple[SkillResource, LearningResource]],
) -> DeterministicAnalysisResult:
    # 1. Insufficient Data Guard
    if not verified_courses:
        return DeterministicAnalysisResult(
            status="insufficient_data",
            alignment_computable=False,
            insufficient_data_reason_ar="لا توجد مقررات معتمدة من الطالب لإجراء التحليل.",
            plan_alignment_score=None,
            mandatory_alignment_score=None,
            elective_alignment_score=None,
            theoretical_coverage_score=None,
            practical_curriculum_score=None,
            individual_mastery_score=None,
            metrics_breakdown_json={"reason": "no_verified_courses"},
            summary_ar="تعذر احتساب نسب التوافق لعدم وجود مقررات معتمدة في الخطة المدخلة.",
            course_comparisons=[],
            skill_assessments=[],
            recommendations=[],
        )

    valid_credits_count = sum(1 for c in verified_courses if c.raw_credits is not None and c.raw_credits > 0)
    unknown_status_count = sum(1 for c in verified_courses if c.raw_status == "unknown")
    total_student_courses = len(verified_courses)

    if (valid_credits_count / total_student_courses) < 0.80:
        return DeterministicAnalysisResult(
            status="insufficient_data",
            alignment_computable=False,
            insufficient_data_reason_ar=(
                f"البيانات غير كافية لحساب نسبة التوافق بدقة: الساعات المعتمدة مكتملة في "
                f"{valid_credits_count} من أصل {total_student_courses} مقررًا فقط (الحد الأدنى المطلوب 80%)."
            ),
            plan_alignment_score=None,
            mandatory_alignment_score=None,
            elective_alignment_score=None,
            theoretical_coverage_score=None,
            practical_curriculum_score=None,
            individual_mastery_score=None,
            metrics_breakdown_json={
                "valid_credits_count": valid_credits_count,
                "total_student_courses": total_student_courses,
            },
            summary_ar="تم إيقاف احتساب النسبة المئوية منعًا لإصدار رقم مضلل بسبب نقص الساعات المعتمدة.",
            course_comparisons=[],
            skill_assessments=[],
            recommendations=[],
        )

    if (unknown_status_count / total_student_courses) > 0.20:
        return DeterministicAnalysisResult(
            status="insufficient_data",
            alignment_computable=False,
            insufficient_data_reason_ar=(
                "البيانات غير كافية: أكثر من 20% من المقررات حالتها غير محددة (passed / in_progress / remaining)."
            ),
            plan_alignment_score=None,
            mandatory_alignment_score=None,
            elective_alignment_score=None,
            theoretical_coverage_score=None,
            practical_curriculum_score=None,
            individual_mastery_score=None,
            metrics_breakdown_json={
                "unknown_status_count": unknown_status_count,
                "total_student_courses": total_student_courses,
            },
            summary_ar="يرجى تحديد حالة اجتياز المقررات في جدول المراجعة قبل احتساب التوافق.",
            course_comparisons=[],
            skill_assessments=[],
            recommendations=[],
        )

    # 2. Course Matching (Deterministic Priority)
    comparisons: list[ComparisonOutput] = []
    matched_ref_ids: set[uuid.UUID] = set()
    passed_matched_ref_courses: dict[uuid.UUID, Course] = {}

    c_mand_earned = Decimal("0")
    c_elec_earned_raw = Decimal("0")
    in_progress_credits = Decimal("0")

    ref_by_id = {rpc.course_id: rpc for rpc in ref_plan_courses}

    for sc in verified_courses:
        if sc.raw_status == "in_progress" and sc.raw_credits:
            in_progress_credits += sc.raw_credits

        sc_code = normalize_course_code(sc.raw_code)
        sc_title = normalize_text(sc.raw_title)

        best_rpc: ReferencePlanCourse | None = None
        best_status = "extra_elective"
        best_method = "none"
        best_sim = 0.0

        # Priority 1: Exact normalized code
        for rpc in ref_plan_courses:
            if rpc.course_id in matched_ref_ids:
                continue
            if sc_code and rpc.course.normalized_code == sc_code:
                best_rpc = rpc
                best_status = "exact_match"
                best_method = "exact_code"
                best_sim = 1.0
                break

        # Priority 2: Exact normalized title (Arabic or English)
        if not best_rpc and sc_title:
            for rpc in ref_plan_courses:
                if rpc.course_id in matched_ref_ids:
                    continue
                if sc_title in {
                    normalize_text(rpc.course.title_ar),
                    normalize_text(rpc.course.title_en),
                }:
                    best_rpc = rpc
                    best_status = "exact_match"
                    best_method = "normalized_title"
                    best_sim = 0.96
                    break

        # Priority 3: Similarity scoring
        if not best_rpc and sc_title:
            top_score = 0.0
            top_rpc = None
            for rpc in ref_plan_courses:
                if rpc.course_id in matched_ref_ids:
                    continue
                sim = max(
                    _title_similarity(sc.raw_title, rpc.course.title_ar),
                    _title_similarity(sc.raw_title, rpc.course.title_en or ""),
                )
                if sim > top_score:
                    top_score = sim
                    top_rpc = rpc
            if top_rpc and top_score >= 0.78:
                best_rpc = top_rpc
                best_status = "equivalent_match"
                best_method = "trigram"
                best_sim = top_score
            elif top_rpc and top_score >= 0.55:
                best_rpc = top_rpc
                best_status = "partial_match"
                best_method = "trigram"
                best_sim = top_score

        credited = Decimal("0")
        if best_rpc:
            matched_ref_ids.add(best_rpc.course_id)
            if sc.raw_status == "passed":
                passed_matched_ref_courses[best_rpc.course_id] = best_rpc.course
                stu_cr = sc.raw_credits or Decimal("0")
                ref_cr = best_rpc.course.credit_hours
                capped_cr = min(ref_cr, stu_cr)
                factor = Decimal("1.0") if best_status in ("exact_match", "equivalent_match") else Decimal("0.5")
                credited = _q2(capped_cr * factor)
                if best_rpc.requirement_type == "mandatory":
                    c_mand_earned += credited
                else:
                    c_elec_earned_raw += credited

            comparisons.append(
                ComparisonOutput(
                    extracted_course_id=sc.id,
                    reference_course_id=best_rpc.course_id,
                    requirement_type=best_rpc.requirement_type,
                    match_status=best_status,
                    match_method=best_method,
                    similarity_score=Decimal(str(round(best_sim, 3))),
                    credited_hours_applied=credited,
                    evidence_json={
                        "student_snippet": sc.source_snippet,
                        "source_page": sc.source_page,
                        "student_status": sc.raw_status,
                        "reference_code": best_rpc.course.code,
                    },
                    explanation_ar=(
                        f"تمت مطابقة '{sc.raw_title}' مع المقرر المرجعي '{best_rpc.course.title_ar}' ({best_rpc.course.code}) "
                        f"بطريقة {best_method}، الحالة الأكاديمية للطالب: {sc.raw_status}، الساعات المحتسبة: {credited}."
                    ),
                )
            )
        else:
            if sc.raw_status == "passed" and sc.raw_credits:
                c_elec_earned_raw += sc.raw_credits
            comparisons.append(
                ComparisonOutput(
                    extracted_course_id=sc.id,
                    reference_course_id=None,
                    requirement_type="elective",
                    match_status="extra_elective",
                    match_method="none",
                    similarity_score=None,
                    credited_hours_applied=Decimal("0"),
                    evidence_json={
                        "student_snippet": sc.source_snippet,
                        "source_page": sc.source_page,
                        "student_status": sc.raw_status,
                    },
                    explanation_ar=f"المقرر '{sc.raw_title}' غير مطابق لمقررات الخطة المرجعية المحددة (يُصنف كمقرر إضافي/اختياري).",
                )
            )

    for rpc in ref_plan_courses:
        if rpc.course_id not in matched_ref_ids:
            comparisons.append(
                ComparisonOutput(
                    extracted_course_id=None,
                    reference_course_id=rpc.course_id,
                    requirement_type=rpc.requirement_type,
                    match_status="missing_from_student",
                    match_method="none",
                    similarity_score=None,
                    credited_hours_applied=Decimal("0"),
                    evidence_json={"reference_code": rpc.course.code, "requirement_type": rpc.requirement_type},
                    explanation_ar=f"المقرر المرجعي '{rpc.course.title_ar}' ({rpc.course.code}) مفقود من المقررات المعتمدة للطالب.",
                )
            )

    # 3. Mathematical Plan Alignment Formulas
    c_mand_req = Decimal(reference_plan.mandatory_credits_required)
    c_elec_req = Decimal(reference_plan.elective_credits_required)
    c_elec_earned = min(c_elec_req, c_elec_earned_raw)
    total_req = c_mand_req + c_elec_req

    mand_score = _q2((c_mand_earned / c_mand_req) * Decimal("100")) if c_mand_req > 0 else None
    elec_score = _q2((c_elec_earned / c_elec_req) * Decimal("100")) if c_elec_req > 0 else None
    total_score = _q2(((c_mand_earned + c_elec_earned) / total_req) * Decimal("100")) if total_req > 0 else None

    # 4. 3-Axis Skill Assessment
    target_skill_ids: list[uuid.UUID] = []
    if career_path:
        target_skill_ids = [ps.skill_id for ps in career_path.path_skills]
    else:
        plan_course_ids = {rpc.course_id for rpc in ref_plan_courses}
        target_skill_ids = list(
            {m.skill_id for m in course_skill_mappings if m.course_id in plan_course_ids}
        )

    mappings_by_skill: dict[uuid.UUID, list[CourseSkillMapping]] = {}
    for m in course_skill_mappings:
        mappings_by_skill.setdefault(m.skill_id, []).append(m)

    evidences_by_skill: dict[uuid.UUID, list[StudentPracticalEvidence]] = {}
    for ev in student_evidences:
        evidences_by_skill.setdefault(ev.skill_id, []).append(ev)

    resources_by_skill: dict[uuid.UUID, list[tuple[SkillResource, LearningResource]]] = {}
    for sr, lr in skill_resources:
        resources_by_skill.setdefault(sr.skill_id, []).append((sr, lr))

    skill_assessments: list[SkillAssessmentOutput] = []
    recommendations: list[RecommendationOutput] = []

    theo_weights = Decimal("0")
    prac_curr_weights = Decimal("0")
    ind_mastery_count = Decimal("0")
    rec_rank = 1

    for sid in target_skill_ids:
        skill = all_skills.get(sid)
        if not skill:
            continue

        passed_mappings = [
            m for m in mappings_by_skill.get(sid, []) if m.course_id in passed_matched_ref_courses
        ]

        # Axis 1: Theoretical Curriculum Coverage
        theo_status = "not_covered"
        theo_evidence: list[dict] = []
        for m in passed_mappings:
            if m.curriculum_coverage_type in ("theoretical_only", "both"):
                c_obj = passed_matched_ref_courses[m.course_id]
                theo_evidence.append(
                    {"course_code": c_obj.code, "course_title": c_obj.title_ar, "depth": m.coverage_depth}
                )
                if m.coverage_depth in ("intermediate", "advanced"):
                    theo_status = "covered"
                elif theo_status != "covered":
                    theo_status = "partial"

        # Axis 2: Practical Curriculum Coverage (requires course.practical_hours > 0 AND practical mapping)
        prac_curr_status = "none"
        prac_curr_evidence: list[dict] = []
        for m in passed_mappings:
            c_obj = passed_matched_ref_courses[m.course_id]
            if c_obj.practical_hours > Decimal("0") and m.curriculum_coverage_type in (
                "practical_only",
                "both",
            ):
                prac_curr_evidence.append(
                    {
                        "course_code": c_obj.code,
                        "practical_hours": str(c_obj.practical_hours),
                        "depth": m.coverage_depth,
                    }
                )
                if m.coverage_depth in ("intermediate", "advanced"):
                    prac_curr_status = "covered"
                elif prac_curr_status != "covered":
                    prac_curr_status = "partial"

        # Axis 3: Verified Individual Practical Mastery (ONLY verified rubric-backed artifact!)
        skill_evs = evidences_by_skill.get(sid, [])
        verified_ev = next((e for e in skill_evs if e.verification_status == "verified"), None)
        pending_ev = next((e for e in skill_evs if e.verification_status == "pending_review"), None)

        if verified_ev:
            ind_status = "verified"
            ev_id = verified_ev.id
            ind_mastery_count += Decimal("1")
        elif pending_ev:
            ind_status = "pending_review"
            ev_id = pending_ev.id
        else:
            ind_status = "unverified"
            ev_id = None

        theo_weights += Decimal("1") if theo_status == "covered" else (Decimal("0.5") if theo_status == "partial" else Decimal("0"))
        prac_curr_weights += Decimal("1") if prac_curr_status == "covered" else (Decimal("0.5") if prac_curr_status == "partial" else Decimal("0"))

        if theo_status == "not_covered" and ind_status != "verified":
            gap_sev = "critical"
        elif theo_status == "covered" and prac_curr_status == "none" and ind_status != "verified":
            gap_sev = "moderate"
        elif ind_status != "verified":
            gap_sev = "minor"
        else:
            gap_sev = "none"

        explanation_parts = [
            f"التغطية النظرية في المنهج: {theo_status}",
            f"التغطية العملية في المنهج: {prac_curr_status}",
            f"الإتقان الفردي الموثق: {ind_status}",
        ]
        if prac_curr_status != "none" and ind_status != "verified":
            explanation_parts.append(
                "(تنبيه أكاديمي: وجود ساعات معملية في المقرر يثبت تغطية المنهج فقط ولا يثبت إتقانك الشخصي دون مشروع أو اختبار عملي موثق)"
            )

        skill_assessments.append(
            SkillAssessmentOutput(
                skill_id=sid,
                theoretical_curriculum_coverage=theo_status,
                practical_curriculum_coverage=prac_curr_status,
                verified_individual_mastery=ind_status,
                practical_evidence_id=ev_id,
                gap_severity=gap_sev,
                evidence_json={
                    "theoretical_courses": theo_evidence,
                    "practical_curriculum_courses": prac_curr_evidence,
                    "individual_evidence_id": str(ev_id) if ev_id else None,
                },
                explanation_ar=" | ".join(explanation_parts),
            )
        )

        # Grounded Recommendations
        if gap_sev != "none":
            target_axis = (
                "theoretical"
                if theo_status == "not_covered"
                else ("practical_curriculum" if prac_curr_status == "none" else "individual_mastery")
            )
            for sr, lr in resources_by_skill.get(sid, []):
                if not lr.is_active:
                    continue
                if target_axis == "theoretical" and not sr.addresses_theoretical:
                    continue
                if target_axis in ("practical_curriculum", "individual_mastery") and not sr.addresses_practical:
                    continue
                recommendations.append(
                    RecommendationOutput(
                        skill_id=sid,
                        learning_resource_id=lr.id,
                        priority_rank=rec_rank,
                        target_gap_axis=target_axis,
                        reason_ar=f"موصى به لسد فجوة ({target_axis}) في مهارة '{skill.name_ar}'.",
                    )
                )
                rec_rank += 1

    n_skills = Decimal(len(skill_assessments))
    theo_score = _q2((theo_weights / n_skills) * Decimal("100")) if n_skills > 0 else None
    prac_curr_score = _q2((prac_curr_weights / n_skills) * Decimal("100")) if n_skills > 0 else None
    ind_score = _q2((ind_mastery_count / n_skills) * Decimal("100")) if n_skills > 0 else None

    summary_ar = (
        f"توافق الخطة الموزون بالساعات للمقررات المجتازة: {total_score}% "
        f"(الإجباري: {c_mand_earned}/{c_mand_req} ساعة، الاختياري: {c_elec_earned}/{c_elec_req} ساعة). "
        f"التغطية النظرية للمهارات: {theo_score or 0}%، التغطية العملية في المنهج: {prac_curr_score or 0}%، "
        f"الإتقان العملي الفردي الموثق: {ind_score or 0}%."
    )

    return DeterministicAnalysisResult(
        status="completed",
        alignment_computable=True,
        insufficient_data_reason_ar=None,
        plan_alignment_score=total_score,
        mandatory_alignment_score=mand_score,
        elective_alignment_score=elec_score,
        theoretical_coverage_score=theo_score,
        practical_curriculum_score=prac_curr_score,
        individual_mastery_score=ind_score,
        metrics_breakdown_json={
            "mandatory_credits_earned": str(c_mand_earned),
            "mandatory_credits_required": int(c_mand_req),
            "elective_credits_earned": str(c_elec_earned),
            "elective_credits_required": int(c_elec_req),
            "in_progress_credits": str(in_progress_credits),
            "skills_evaluated": len(skill_assessments),
        },
        summary_ar=summary_ar,
        course_comparisons=comparisons,
        skill_assessments=skill_assessments,
        recommendations=recommendations,
    )
