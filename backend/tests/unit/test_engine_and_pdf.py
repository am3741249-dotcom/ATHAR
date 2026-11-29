from datetime import date, datetime, timezone
from decimal import Decimal
import uuid

import fitz

from app.adapters.pdf_parser import extract_courses_from_pdf_bytes, verify_snippet_in_page
from app.core.normalization import normalize_course_code, normalize_text
from app.modules.analysis.engine import run_deterministic_analysis
from app.modules.catalog.models import Course, ReferencePlan, ReferencePlanCourse
from app.modules.mastery.models import StudentPracticalEvidence
from app.modules.plans.models import ExtractedCourse
from app.modules.skills_careers.models import CareerPath, CareerPathSkill, CourseSkillMapping, Skill


def _build_pdf_with_lines(lines: list[str]) -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    y = 72
    for line in lines:
        page.insert_text((50, y), line, fontsize=11)
        y += 20
    data = doc.tobytes()
    doc.close()
    return data


def _build_blank_scanned_pdf() -> bytes:
    doc = fitz.open()
    doc.new_page()  # No text layer
    data = doc.tobytes()
    doc.close()
    return data


def test_pdf_extraction_matches_exact_snippets_and_rejects_scanned():
    lines = [
        "IT101 | Introduction to Programming | 3 credits | Passed",
        "IT202 | Computer Networks | 3 credits | In Progress",
    ]
    pdf_bytes = _build_pdf_with_lines(lines)
    res = extract_courses_from_pdf_bytes(pdf_bytes)

    assert res.is_scanned_without_text is False
    assert res.page_count == 1
    assert len(res.courses) == 2

    c1, c2 = res.courses
    assert c1.raw_code == "IT101"
    assert c1.raw_credits == Decimal("3")
    assert c1.raw_status == "passed"
    assert c1.source_page == 1
    assert c1.snippet_verified_in_pdf is True
    assert verify_snippet_in_page(c1.source_snippet, res.pages_text[1]) is True

    assert c2.raw_code == "IT202"
    assert c2.raw_status == "in_progress"

    # Anti-hallucination snippet guard catches fabricated snippets
    assert verify_snippet_in_page("CS999 | Quantum Magic | 3", res.pages_text[1]) is False

    # Scanned/blank PDF refuses to invent courses
    scanned_res = extract_courses_from_pdf_bytes(_build_blank_scanned_pdf())
    assert scanned_res.is_scanned_without_text is True
    assert scanned_res.courses == []


def test_alignment_formulas_insufficient_data_and_three_axis_skills():
    plan_id = uuid.uuid4()
    student_id = uuid.uuid4()
    major_id = uuid.uuid4()

    c1_id, c2_id, c3_id = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    c1 = Course(
        id=c1_id,
        code="IT101",
        normalized_code="IT101",
        title_ar="البرمجة",
        title_en="Programming",
        normalized_title=normalize_text("البرمجة Programming"),
        credit_hours=Decimal("3"),
        theory_hours=Decimal("2"),
        practical_hours=Decimal("1"),
    )
    c2 = Course(
        id=c2_id,
        code="IT202",
        normalized_code="IT202",
        title_ar="الشبكات",
        title_en="Networks",
        normalized_title=normalize_text("الشبكات Networks"),
        credit_hours=Decimal("3"),
        theory_hours=Decimal("3"),
        practical_hours=Decimal("0"),
    )
    c3 = Course(
        id=c3_id,
        code="IT401",
        normalized_code="IT401",
        title_ar="الحوسبة السحابية",
        title_en="Cloud",
        normalized_title=normalize_text("الحوسبة السحابية Cloud"),
        credit_hours=Decimal("3"),
        theory_hours=Decimal("2"),
        practical_hours=Decimal("1"),
    )

    ref_plan = ReferencePlan(
        id=plan_id,
        major_id=major_id,
        plan_scope="standard_benchmark",
        university_name_display="Demo",
        title_ar="Demo IT Plan",
        version="1",
        total_credits=9,
        mandatory_credits_required=6,
        elective_credits_required=3,
        source_title="Demo",
        source_document_ref="demo://1",
        academic_year="2025-2026",
        collected_at=date(2026, 1, 1),
        verification_status="verified",
        is_published=True,
    )
    rpcs = [
        ReferencePlanCourse(reference_plan_id=plan_id, course_id=c1_id, requirement_type="mandatory", course=c1),
        ReferencePlanCourse(reference_plan_id=plan_id, course_id=c2_id, requirement_type="mandatory", course=c2),
        ReferencePlanCourse(reference_plan_id=plan_id, course_id=c3_id, requirement_type="elective", course=c3),
    ]

    s1_id, s2_id = uuid.uuid4(), uuid.uuid4()
    skills = {
        s1_id: Skill(id=s1_id, slug="prog", name_ar="البرمجة", name_en="Programming", normalized_name="prog", category="software", description_ar="desc"),
        s2_id: Skill(id=s2_id, slug="net", name_ar="الشبكات", name_en="Networks", normalized_name="net", category="networking", description_ar="desc"),
    }
    csm = [
        CourseSkillMapping(course_id=c1_id, skill_id=s1_id, curriculum_coverage_type="both", coverage_depth="intermediate", evidence_note="lab"),
        CourseSkillMapping(course_id=c2_id, skill_id=s2_id, curriculum_coverage_type="theoretical_only", coverage_depth="intermediate", evidence_note="theory"),
    ]
    cp = CareerPath(
        id=uuid.uuid4(),
        major_id=major_id,
        slug="test-cp",
        title_ar="مسار",
        title_en="Path",
        normalized_name="path",
        description_ar="desc",
        path_skills=[
            CareerPathSkill(skill_id=s1_id, priority="core", requires_practical_mastery=True, required_rubric_level="applied"),
            CareerPathSkill(skill_id=s2_id, priority="core", requires_practical_mastery=True, required_rubric_level="applied"),
        ],
    )

    # Case A: Insufficient data (missing credits on >20% courses -> refuses percentage)
    insufficient_courses = [
        ExtractedCourse(
            id=uuid.uuid4(),
            uploaded_plan_id=uuid.uuid4(),
            raw_code="IT101",
            raw_title="Programming",
            raw_credits=None,
            raw_status="passed",
            source_page=1,
            source_snippet="IT101 Programming",
            snippet_verified_in_pdf=True,
            extraction_confidence=Decimal("0.9"),
            student_verified=True,
        )
    ]
    insuff_res = run_deterministic_analysis(
        verified_courses=insufficient_courses,
        reference_plan=ref_plan,
        ref_plan_courses=rpcs,
        career_path=cp,
        all_skills=skills,
        course_skill_mappings=csm,
        student_evidences=[],
        skill_resources=[],
    )
    assert insuff_res.alignment_computable is False
    assert insuff_res.plan_alignment_score is None
    assert insuff_res.insufficient_data_reason_ar is not None

    # Case B: Valid courses: IT101 passed (3cr, has lab), IT202 in_progress (3cr, must NOT count in earned!), 2 extra electives (6cr passed, capped at 3cr!)
    student_courses = [
        ExtractedCourse(
            id=uuid.uuid4(),
            uploaded_plan_id=uuid.uuid4(),
            raw_code="IT101",
            raw_title="Programming",
            raw_credits=Decimal("3"),
            raw_status="passed",
            source_page=1,
            source_snippet="IT101 Programming 3 passed",
            snippet_verified_in_pdf=True,
            extraction_confidence=Decimal("0.95"),
            student_verified=True,
        ),
        ExtractedCourse(
            id=uuid.uuid4(),
            uploaded_plan_id=uuid.uuid4(),
            raw_code="IT202",
            raw_title="Networks",
            raw_credits=Decimal("3"),
            raw_status="in_progress",
            source_page=1,
            source_snippet="IT202 Networks 3 in progress",
            snippet_verified_in_pdf=True,
            extraction_confidence=Decimal("0.95"),
            student_verified=True,
        ),
        ExtractedCourse(
            id=uuid.uuid4(),
            uploaded_plan_id=uuid.uuid4(),
            raw_code="IT401",
            raw_title="Cloud",
            raw_credits=Decimal("3"),
            raw_status="passed",
            source_page=1,
            source_snippet="IT401 Cloud 3 passed",
            snippet_verified_in_pdf=True,
            extraction_confidence=Decimal("0.95"),
            student_verified=True,
        ),
        ExtractedCourse(
            id=uuid.uuid4(),
            uploaded_plan_id=uuid.uuid4(),
            raw_code="EL999",
            raw_title="Extra Elective",
            raw_credits=Decimal("3"),
            raw_status="passed",
            source_page=1,
            source_snippet="EL999 Extra Elective 3 passed",
            snippet_verified_in_pdf=True,
            extraction_confidence=Decimal("0.95"),
            student_verified=True,
        ),
    ]

    res = run_deterministic_analysis(
        verified_courses=student_courses,
        reference_plan=ref_plan,
        ref_plan_courses=rpcs,
        career_path=cp,
        all_skills=skills,
        course_skill_mappings=csm,
        student_evidences=[],
        skill_resources=[],
    )
    assert res.alignment_computable is True
    # Mandatory earned = 3/6 (50%), Elective earned capped at 3/3 (100%), Total = 6/9 = 66.67%
    assert res.mandatory_alignment_score == Decimal("50.00")
    assert res.elective_alignment_score == Decimal("100.00")
    assert res.plan_alignment_score == Decimal("66.67")
    assert res.metrics_breakdown_json["in_progress_credits"] == "3"

    # 3-Axis Skill check: IT101 has practical_hours=1 -> practical_curriculum_coverage='covered',
    # YET verified_individual_mastery MUST remain 'unverified' because there is no verified evidence!
    by_skill = {sa.skill_id: sa for sa in res.skill_assessments}
    assert by_skill[s1_id].theoretical_curriculum_coverage == "covered"
    assert by_skill[s1_id].practical_curriculum_coverage == "covered"
    assert by_skill[s1_id].verified_individual_mastery == "unverified"
    assert res.individual_mastery_score == Decimal("0.00")

    # Now add a verified individual practical evidence for s1_id
    verified_ev = StudentPracticalEvidence(
        id=uuid.uuid4(),
        student_id=student_id,
        skill_id=s1_id,
        rubric_criterion_id=uuid.uuid4(),
        evidence_type="capstone_project",
        title_ar="مشروع بايثون",
        artifact_url_or_ref="https://github.com/example/proj",
        evaluation_score=Decimal("90"),
        verification_status="verified",
        verified_by_user_id=uuid.uuid4(),
        verified_at=datetime.now(timezone.utc),
    )
    res_with_ev = run_deterministic_analysis(
        verified_courses=student_courses,
        reference_plan=ref_plan,
        ref_plan_courses=rpcs,
        career_path=cp,
        all_skills=skills,
        course_skill_mappings=csm,
        student_evidences=[verified_ev],
        skill_resources=[],
    )
    by_skill_ev = {sa.skill_id: sa for sa in res_with_ev.skill_assessments}
    assert by_skill_ev[s1_id].verified_individual_mastery == "verified"
    assert res_with_ev.individual_mastery_score == Decimal("50.00")
