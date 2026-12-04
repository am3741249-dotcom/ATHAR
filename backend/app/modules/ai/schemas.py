import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AIStatusResponse(BaseModel):
    enabled: bool
    configured: bool
    provider: str
    model: str
    message_ar: str
    max_input_chars: int
    rate_limit_per_minute: int
    daily_limit_per_user: int


class ChatMessageIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2500)


class AIContextScopeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    major_slug_or_id: str | None = Field(default=None, max_length=120)
    career_path_slug_or_id: str | None = Field(default=None, max_length=120)
    uploaded_plan_id: uuid.UUID | None = None
    use_personal_context: bool = False
    personal_context_consent: bool = False


class AIChatRequest(AIContextScopeIn):
    message: str = Field(min_length=1, max_length=2500)
    history: list[ChatMessageIn] = Field(default_factory=list, max_length=12)


class AIStudyAdviceRequest(AIContextScopeIn):
    focus_question: str | None = Field(default=None, max_length=1000)


class AISkillGapRequest(AIContextScopeIn):
    target_career_text: str | None = Field(default=None, max_length=200)


class AILearningRoadmapRequest(AIContextScopeIn):
    current_level: Literal["beginner", "intermediate", "advanced"] = "beginner"
    weekly_hours: int | None = Field(default=None, ge=1, le=60)
    target_months: int | None = Field(default=None, ge=1, le=24)
    desired_career: str | None = Field(default=None, max_length=200)


class AIExplainStudyPlanRequest(AIContextScopeIn):
    question: str | None = Field(default=None, max_length=1200)


class AISourceCitation(BaseModel):
    entity_type: Literal["major", "course", "career_path", "skill", "learning_resource", "plan", "report"]
    id: str | None = None
    label: str
    route: str | None = None


class AIContextSummaryOut(BaseModel):
    major_name_ar: str | None = None
    major_slug: str | None = None
    career_path_title_ar: str | None = None
    career_path_slug: str | None = None
    has_verified_reference_plan: bool = False
    included_personal_context: bool = False
    verified_courses_count: int = 0
    unverified_courses_count: int = 0
    evidenced_skills_count: int = 0
    reports_count: int = 0


class SkillGapItemOut(BaseModel):
    skill_id: str
    name_ar: str
    name_en: str
    priority: str
    status: Literal["verified_evidence", "pending_review", "missing_or_unverified"]
    requires_practical_mastery: bool


class SkillGapBreakdownOut(BaseModel):
    career_path_title_ar: str
    evidenced_skills: list[SkillGapItemOut] = []
    pending_skills: list[SkillGapItemOut] = []
    missing_or_unverified_skills: list[SkillGapItemOut] = []
    recommended_resources: list[AISourceCitation] = []


class AIAdviceResponse(BaseModel):
    answer: str
    mode: Literal["chat", "study_advice", "skill_gap", "learning_roadmap", "explain_study_plan"]
    grounding_mode: Literal["athar_data", "mixed", "general_guidance"]
    provider: str
    model: str
    context_summary: AIContextSummaryOut
    citations: list[AISourceCitation] = []
    suggested_followups: list[str] = []
    skill_gap_breakdown: SkillGapBreakdownOut | None = None
    disclaimer_ar: str
