import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field


class UniversityOut(BaseModel):
    id: uuid.UUID
    code: str
    name_ar: str
    name_en: str
    country: str
    official_website: str | None
    is_demo: bool
    is_active: bool


class MajorOut(BaseModel):
    id: uuid.UUID
    slug: str
    name_ar: str
    name_en: str
    description_ar: str
    is_demo: bool
    is_active: bool


class LearningOutcomeOut(BaseModel):
    id: uuid.UUID
    code: str
    description_ar: str
    bloom_level: str
    outcome_domain: str


class CourseOut(BaseModel):
    id: uuid.UUID
    university_id: uuid.UUID | None
    code: str
    title_ar: str
    title_en: str | None
    description_ar: str | None
    credit_hours: Decimal
    theory_hours: Decimal
    practical_hours: Decimal
    level: int | None
    is_demo: bool
    learning_outcomes: list[LearningOutcomeOut] = []


class ReferencePlanCourseOut(BaseModel):
    id: uuid.UUID
    requirement_type: str
    recommended_semester: int | None
    elective_group_code: str | None
    course: CourseOut


class ReferencePlanSummaryOut(BaseModel):
    id: uuid.UUID
    major_id: uuid.UUID
    university_id: uuid.UUID | None
    plan_scope: str
    university_name_display: str
    title_ar: str
    version: str
    total_credits: int
    mandatory_credits_required: int
    elective_credits_required: int
    source_title: str
    source_url: str | None
    source_document_ref: str | None
    academic_year: str
    collected_at: date
    verification_status: str
    reviewed_at: datetime | None
    is_published: bool
    is_demo: bool


class ReferencePlanDetailOut(ReferencePlanSummaryOut):
    courses: list[ReferencePlanCourseOut]


class SkillBriefOut(BaseModel):
    id: uuid.UUID
    slug: str
    name_ar: str
    name_en: str
    category: str
    description_ar: str


class CareerPathBriefOut(BaseModel):
    id: uuid.UUID
    slug: str
    title_ar: str
    title_en: str
    description_ar: str
    is_demo: bool


class MajorDetailOut(BaseModel):
    major: MajorOut
    reference_plans: list[ReferencePlanSummaryOut]
    career_paths: list[CareerPathBriefOut]
    featured_courses: list[CourseOut]
    featured_skills: list[SkillBriefOut]


class AdminCreateUniversity(BaseModel):
    code: str = Field(min_length=2, max_length=32)
    name_ar: str = Field(min_length=2, max_length=200)
    name_en: str = Field(min_length=2, max_length=200)
    country: str = Field(min_length=2, max_length=100)
    official_website: str | None = None
    is_demo: bool = False


class AdminCreateMajor(BaseModel):
    slug: str = Field(min_length=2, max_length=100, pattern=r"^[a-z0-9-]+$")
    name_ar: str = Field(min_length=2, max_length=200)
    name_en: str = Field(min_length=2, max_length=200)
    description_ar: str = Field(min_length=5)
    is_demo: bool = False


class AdminCreateCourse(BaseModel):
    university_id: uuid.UUID | None = None
    code: str = Field(min_length=2, max_length=40)
    title_ar: str = Field(min_length=2, max_length=250)
    title_en: str | None = None
    description_ar: str | None = None
    credit_hours: Decimal = Field(gt=0)
    theory_hours: Decimal = Field(ge=0, default=Decimal("0"))
    practical_hours: Decimal = Field(ge=0, default=Decimal("0"))
    level: int | None = Field(default=None, ge=1, le=10)
    is_demo: bool = False


class AdminCreateLearningOutcome(BaseModel):
    code: str = Field(min_length=1, max_length=30)
    description_ar: str = Field(min_length=3)
    bloom_level: Literal["remember", "understand", "apply", "analyze", "evaluate", "create"]
    outcome_domain: Literal["theoretical", "practical", "both"]


class AdminCreateReferencePlan(BaseModel):
    major_id: uuid.UUID
    university_id: uuid.UUID | None = None
    plan_scope: Literal["university_specific", "standard_benchmark"]
    university_name_display: str = Field(min_length=2, max_length=200)
    title_ar: str = Field(min_length=3, max_length=250)
    version: str = Field(min_length=1, max_length=40)
    total_credits: int = Field(gt=0)
    mandatory_credits_required: int = Field(ge=0)
    elective_credits_required: int = Field(ge=0)
    source_title: str = Field(min_length=3, max_length=250)
    source_url: str | None = None
    source_document_ref: str | None = None
    academic_year: str = Field(min_length=4, max_length=20)
    collected_at: date
    is_demo: bool = False


class AdminAttachCourseToPlan(BaseModel):
    course_id: uuid.UUID
    requirement_type: Literal["mandatory", "elective", "general"]
    recommended_semester: int | None = Field(default=None, ge=1, le=12)
    elective_group_code: str | None = None


class AdminVerifyPlanRequest(BaseModel):
    review_notes: str | None = None
