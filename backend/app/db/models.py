from app.modules.auth.models import AuditLog, RefreshToken, StudentProfile, User
from app.modules.catalog.models import (
    Course,
    LearningOutcome,
    Major,
    ReferencePlan,
    ReferencePlanCourse,
    University,
)
from app.modules.skills_careers.models import (
    CareerPath,
    CareerPathSkill,
    CourseSkillMapping,
    LearningResource,
    OutcomeSkillMapping,
    PracticalRubricCriterion,
    Skill,
    SkillResource,
)
from app.modules.mastery.models import StudentPracticalEvidence
from app.modules.plans.models import BackgroundJob, ExtractedCourse, UploadedPlan
from app.modules.analysis.models import (
    AnalysisReport,
    ReportCourseComparison,
    ReportRecommendation,
    ReportSkillAssessment,
)

__all__ = [
    "User",
    "StudentProfile",
    "RefreshToken",
    "AuditLog",
    "University",
    "Major",
    "ReferencePlan",
    "Course",
    "ReferencePlanCourse",
    "LearningOutcome",
    "Skill",
    "CourseSkillMapping",
    "OutcomeSkillMapping",
    "CareerPath",
    "CareerPathSkill",
    "PracticalRubricCriterion",
    "LearningResource",
    "SkillResource",
    "StudentPracticalEvidence",
    "UploadedPlan",
    "BackgroundJob",
    "ExtractedCourse",
    "AnalysisReport",
    "ReportCourseComparison",
    "ReportSkillAssessment",
    "ReportRecommendation",
]
