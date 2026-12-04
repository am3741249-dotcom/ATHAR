from collections.abc import Callable
from typing import Literal

from fastapi import status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, settings
from app.core.exceptions import AtharError
from app.modules.ai.context_builder import AcademicContextBundle, build_academic_context
from app.modules.ai.exceptions import AIConsentRequiredError
from app.modules.ai.prompts import (
    ATHAR_AI_SYSTEM_PROMPT,
    NO_VERIFIED_PLAN_SENTENCE,
    build_chat_user_prompt,
    build_explain_study_plan_prompt,
    build_learning_roadmap_prompt,
    build_skill_gap_prompt,
    build_study_advice_prompt,
)
from app.modules.ai.providers import BaseAIProvider, LLMMessage, LLMRequest, create_ai_provider
from app.modules.ai.rate_limiter import AIRateLimiter, ai_rate_limiter
from app.modules.ai.schemas import (
    AIAdviceResponse,
    AIChatRequest,
    AIContextScopeIn,
    AIExplainStudyPlanRequest,
    AILearningRoadmapRequest,
    AISkillGapRequest,
    AIStatusResponse,
    AIStudyAdviceRequest,
)
from app.modules.auth.models import User

_DEFAULT_FOLLOWUPS: dict[str, list[str]] = {
    "chat": [
        "حلّل فجوات مهاراتي.",
        "اشرح مقررات تخصصي.",
        "ابنِ لي خارطة تعلم.",
    ],
    "study_advice": [
        "ما الخطوة العملية التالية لتطوير مستواي؟",
        "حلّل فجوات مهاراتي وفق مساري المستهدف.",
    ],
    "skill_gap": [
        "ابنِ لي خارطة تعلم لسد المهارات الناقصة.",
        "ما المشاريع العملية المناسبة لبناء هذه المهارات؟",
    ],
    "learning_roadmap": [
        "ما أهم مشروع عملي أبدأ به هذا الأسبوع؟",
        "كيف أُقيّم تقدمي بعد إتمام المرحلة الأولى؟",
    ],
    "explain_study_plan": [
        "ما المقررات الأكثر ارتباطًا بمساري المهني؟",
        "ما الذي أحتاج تعلمه عمليًا بجانب المنهج؟",
    ],
}


class AIService:
    """Coordinates AI configuration checks, consent, rate limits, context retrieval, and LLM calls."""

    def __init__(
        self,
        *,
        cfg: Settings | None = None,
        provider_factory: Callable[[Settings], BaseAIProvider] = create_ai_provider,
        limiter: AIRateLimiter = ai_rate_limiter,
    ) -> None:
        self._cfg = cfg
        self._provider_factory = provider_factory
        self._limiter = limiter

    def _active_cfg(self) -> Settings:
        return self._cfg if self._cfg is not None else settings

    def get_status(self) -> AIStatusResponse:
        cfg = self._active_cfg()
        configured = cfg.ai_is_configured
        if not cfg.ai_enabled:
            msg = "مساعد أثَر الذكي معطّل حاليًا من إعدادات الخادم (ATHAR_AI_ENABLED=false)."
        elif not cfg.active_ai_api_key:
            msg = f"تم تفعيل المساعد، لكن مفتاح مزود ({cfg.ai_provider}) غير مضبوط على الخادم."
        else:
            msg = "مساعد أثَر الذكي جاهز ومتصل بالمزود المعتمد."

        return AIStatusResponse(
            enabled=cfg.ai_enabled,
            configured=configured,
            provider=cfg.ai_provider,
            model=cfg.effective_ai_model,
            message_ar=msg,
            max_input_chars=cfg.ai_max_input_chars,
            rate_limit_per_minute=cfg.ai_rate_limit_per_minute,
            daily_limit_per_user=cfg.ai_daily_limit_per_user,
        )

    def _validate_consent_and_limits(
        self,
        *,
        current_user: User,
        scope: AIContextScopeIn,
        input_text: str,
    ) -> Settings:
        cfg = self._active_cfg()
        if scope.use_personal_context and not scope.personal_context_consent:
            raise AIConsentRequiredError()

        if len(input_text) > cfg.ai_max_input_chars:
            raise AtharError(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                code="AI_INPUT_TOO_LONG",
                message_ar=f"يتجاوز النص المدخل الحد الأقصى المسموح به ({cfg.ai_max_input_chars} حرف).",
            )

        # Ensure provider is configured BEFORE consuming rate-limit budget
        self._provider_factory(cfg)

        self._limiter.check_and_record(
            str(current_user.id),
            per_minute_limit=cfg.ai_rate_limit_per_minute,
            daily_limit=cfg.ai_daily_limit_per_user,
        )
        return cfg

    def _build_disclaimer(self, bundle: AcademicContextBundle, mode: str) -> str:
        if bundle.summary.major_slug and not bundle.summary.has_verified_reference_plan:
            return NO_VERIFIED_PLAN_SENTENCE
        if mode == "learning_roadmap":
            return (
                "التقديرات الزمنية وخارطة التعلم إرشادات تعليمية مقترحة ولا تضمن نتائج توظيف أو اعتمادًا أكاديميًا رسميًا."
            )
        return (
            "إرشادات مساعد أثَر الذكي تعليمية مساعدة ولا تُعد بديلًا عن المرشد الأكاديمي أو الجهة الجامعية الرسمية."
        )

    async def _invoke(
        self,
        *,
        db: AsyncSession,
        current_user: User,
        scope: AIContextScopeIn,
        mode: Literal["chat", "study_advice", "skill_gap", "learning_roadmap", "explain_study_plan"],
        user_input_text: str,
        prompt_builder: Callable[[AcademicContextBundle], str],
        history: list[LLMMessage] | None = None,
        compute_skill_gap: bool = False,
    ) -> AIAdviceResponse:
        cfg = self._validate_consent_and_limits(
            current_user=current_user,
            scope=scope,
            input_text=user_input_text,
        )
        provider = self._provider_factory(cfg)

        bundle = await build_academic_context(
            db,
            current_user=current_user,
            scope=scope,
            compute_skill_gap=compute_skill_gap,
        )

        messages: list[LLMMessage] = []
        if history:
            messages.extend(history[-cfg.ai_max_history_messages :])
        messages.append(LLMMessage(role="user", content=prompt_builder(bundle)))

        llm_res = await provider.generate(
            LLMRequest(
                system_prompt=ATHAR_AI_SYSTEM_PROMPT,
                messages=messages,
                max_output_tokens=cfg.ai_max_output_tokens,
                temperature=0.25,
            )
        )

        return AIAdviceResponse(
            answer=llm_res.text,
            mode=mode,
            grounding_mode=bundle.grounding_mode,
            provider=llm_res.provider,
            model=llm_res.model,
            context_summary=bundle.summary,
            citations=bundle.citations,
            suggested_followups=_DEFAULT_FOLLOWUPS.get(mode, []),
            skill_gap_breakdown=bundle.skill_gap_breakdown,
            disclaimer_ar=self._build_disclaimer(bundle, mode),
        )

    async def chat(
        self,
        db: AsyncSession,
        *,
        current_user: User,
        req: AIChatRequest,
    ) -> AIAdviceResponse:
        history_msgs = [LLMMessage(role=m.role, content=m.content) for m in req.history]
        return await self._invoke(
            db=db,
            current_user=current_user,
            scope=req,
            mode="chat",
            user_input_text=req.message,
            prompt_builder=lambda bundle: build_chat_user_prompt(req, bundle),
            history=history_msgs,
        )

    async def study_advice(
        self,
        db: AsyncSession,
        *,
        current_user: User,
        req: AIStudyAdviceRequest,
    ) -> AIAdviceResponse:
        return await self._invoke(
            db=db,
            current_user=current_user,
            scope=req,
            mode="study_advice",
            user_input_text=req.focus_question or "",
            prompt_builder=lambda bundle: build_study_advice_prompt(req, bundle),
        )

    async def skill_gap_analysis(
        self,
        db: AsyncSession,
        *,
        current_user: User,
        req: AISkillGapRequest,
    ) -> AIAdviceResponse:
        return await self._invoke(
            db=db,
            current_user=current_user,
            scope=req,
            mode="skill_gap",
            user_input_text=req.target_career_text or "",
            prompt_builder=lambda bundle: build_skill_gap_prompt(req, bundle),
            compute_skill_gap=True,
        )

    async def learning_roadmap(
        self,
        db: AsyncSession,
        *,
        current_user: User,
        req: AILearningRoadmapRequest,
    ) -> AIAdviceResponse:
        return await self._invoke(
            db=db,
            current_user=current_user,
            scope=req,
            mode="learning_roadmap",
            user_input_text=req.desired_career or "",
            prompt_builder=lambda bundle: build_learning_roadmap_prompt(req, bundle),
        )

    async def explain_study_plan(
        self,
        db: AsyncSession,
        *,
        current_user: User,
        req: AIExplainStudyPlanRequest,
    ) -> AIAdviceResponse:
        return await self._invoke(
            db=db,
            current_user=current_user,
            scope=req,
            mode="explain_study_plan",
            user_input_text=req.question or "",
            prompt_builder=lambda bundle: build_explain_study_plan_prompt(req, bundle),
        )


ai_service = AIService()
