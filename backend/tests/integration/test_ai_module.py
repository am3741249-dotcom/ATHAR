import httpx
import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.modules.ai.providers.base import BaseAIProvider, LLMRequest, LLMResponse
from app.modules.ai.providers.factory import create_ai_provider
from app.modules.ai.providers.gemini import GeminiProvider
from app.modules.ai.providers.openai import OpenAIProvider
from app.modules.ai.rate_limiter import ai_rate_limiter
from app.modules.ai.service import ai_service
from app.modules.catalog.models import Course, Major, ReferencePlan, ReferencePlanCourse, University
from app.modules.mastery.models import StudentPracticalEvidence
from app.modules.plans.models import ExtractedCourse, UploadedPlan
from app.modules.skills_careers.models import (
    CareerPath,
    CareerPathSkill,
    CourseSkillMapping,
    LearningResource,
    PracticalRubricCriterion,
    Skill,
    SkillResource,
)


class _RecordingMockProvider(BaseAIProvider):
    provider_name = "gemini"

    def __init__(self, reply: str = "استجابة تجريبية مبنية على بيانات أثَر.") -> None:
        self.reply = reply
        self.calls: list[LLMRequest] = []

    async def generate(self, request: LLMRequest) -> LLMResponse:
        self.calls.append(request)
        return LLMResponse(
            text=self.reply,
            provider="gemini",
            model="gemini-3.5-flash-lite",
            prompt_tokens=100,
            completion_tokens=40,
        )


@pytest.fixture(autouse=True)
def _reset_limiter():
    ai_rate_limiter.reset()
    yield
    ai_rate_limiter.reset()


def _enable_mock_ai(monkeypatch, provider: BaseAIProvider) -> Settings:
    cfg = Settings(
        _env_file=None,
        ai_enabled=True,
        ai_provider="gemini",
        ai_model="gemini-3.5-flash-lite",
        gemini_api_key="test-fake-gemini-key",
        ai_rate_limit_per_minute=10,
        ai_daily_limit_per_user=50,
    )
    monkeypatch.setattr(ai_service, "_cfg", cfg)
    monkeypatch.setattr(ai_service, "_provider_factory", lambda _c: provider)
    return cfg


def test_ai_settings_defaults_and_model_resolution():
    default_cfg = Settings(_env_file=None)
    assert default_cfg.ai_enabled is False
    assert default_cfg.ai_is_configured is False
    assert default_cfg.effective_ai_model == "gemini-3.5-flash-lite"

    override_cfg = Settings(
        _env_file=None,
        ai_enabled=True,
        ai_provider="gemini",
        ai_model="gemini-3.5-pro",
        gemini_api_key="test-key",
    )
    assert override_cfg.effective_ai_model == "gemini-3.5-pro"
    gemini_provider = create_ai_provider(override_cfg)
    assert isinstance(gemini_provider, GeminiProvider)
    assert gemini_provider._model == "gemini-3.5-pro"

    openai_cfg = Settings(
        _env_file=None,
        ai_enabled=True,
        ai_provider="openai",
        openai_api_key="sk-test-123",
    )
    assert openai_cfg.effective_ai_model == "gpt-4o-mini"
    assert openai_cfg.ai_is_configured is True


@pytest.mark.asyncio
async def test_ai_status_and_unconfigured_behavior(client, monkeypatch):
    # Unauthenticated -> 401
    assert (await client.get("/api/v1/ai/status")).status_code == 401
    assert (await client.post("/api/v1/ai/chat", json={"message": "مرحبا"})).status_code == 401

    await client.post(
        "/api/v1/auth/register",
        json={"email": "s1@example.com", "password": "StudentPass123!", "full_name": "طالب أول"},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "s1@example.com", "password": "StudentPass123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    disabled_cfg = Settings(_env_file=None, ai_enabled=False, gemini_api_key=None)
    monkeypatch.setattr(ai_service, "_cfg", disabled_cfg)

    status_res = await client.get("/api/v1/ai/status", headers=headers)
    assert status_res.status_code == 200
    assert status_res.json()["configured"] is False
    assert "gemini_api_key" not in status_res.text

    # Chat must fail cleanly with 503 AI_NOT_CONFIGURED (never fake AI response)
    chat_res = await client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "ما أهم مهارات تقنية المعلومات؟"},
    )
    assert chat_res.status_code == 503
    assert chat_res.json()["error"]["code"] == "AI_NOT_CONFIGURED"


@pytest.mark.asyncio
async def test_ai_blocks_admin_and_enforces_consent_and_idor(client, admin_user, test_db, monkeypatch):
    mock_provider = _RecordingMockProvider()
    _enable_mock_ai(monkeypatch, mock_provider)

    # Admin blocked from student AI endpoints -> 403
    adm_login = await client.post(
        "/api/v1/auth/login",
        json={"email": "admin@example.com", "password": "StrongAdminPass123!"},
    )
    adm_headers = {"Authorization": f"Bearer {adm_login.json()['access_token']}"}
    assert (
        await client.post("/api/v1/ai/chat", headers=adm_headers, json={"message": "test"})
    ).status_code == 403

    # Register Student A & Student B
    for idx in ("a", "b"):
        await client.post(
            "/api/v1/auth/register",
            json={
                "email": f"ai_stu_{idx}@example.com",
                "password": "StudentPass123!",
                "full_name": f"طالب {idx}",
            },
        )
    tok_a = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "ai_stu_a@example.com", "password": "StudentPass123!"},
        )
    ).json()["access_token"]
    tok_b = (
        await client.post(
            "/api/v1/auth/login",
            json={"email": "ai_stu_b@example.com", "password": "StudentPass123!"},
        )
    ).json()["access_token"]
    headers_b = {"Authorization": f"Bearer {tok_b}"}

    # Consent enforcement: use_personal_context=True without personal_context_consent=True -> 400
    no_consent = await client.post(
        "/api/v1/ai/chat",
        headers=headers_b,
        json={
            "message": "اشرح خطتي",
            "use_personal_context": True,
            "personal_context_consent": False,
        },
    )
    assert no_consent.status_code == 400
    assert no_consent.json()["error"]["code"] == "CONSENT_REQUIRED"

    # Seed Major + Student A's private UploadedPlan
    async with test_db() as db:
        from app.modules.auth.models import User

        stu_a = (
            await db.execute(select(User).where(User.email == "ai_stu_a@example.com"))
        ).scalar_one()
        major = Major(
            slug="cs-ai-test",
            name_ar="علوم الحاسوب",
            name_en="Computer Science",
            normalized_name="computer science",
            description_ar="تخصص علوم الحاسوب.",
        )
        db.add(major)
        await db.flush()
        plan_a = UploadedPlan(
            student_id=stu_a.id,
            major_id=major.id,
            storage_key="plans/a/secret.pdf",
            original_filename="student_a_secret_plan.pdf",
            file_hash_sha256="0" * 64,
            file_size_bytes=1024,
            extraction_status="extracted",
        )
        db.add(plan_a)
        await db.flush()
        db.add(
            ExtractedCourse(
                uploaded_plan_id=plan_a.id,
                raw_code="SECRET999",
                raw_title="SECRET STUDENT A COURSE",
                raw_status="passed",
                source_page=1,
                source_snippet="SECRET STUDENT A COURSE",
                student_verified=True,
            )
        )
        await db.commit()
        plan_a_id = str(plan_a.id)

    # IDOR check: Student B cannot pass Student A's uploaded_plan_id -> 404
    idor_res = await client.post(
        "/api/v1/ai/chat",
        headers=headers_b,
        json={
            "message": "اقرأ هذه الخطة",
            "uploaded_plan_id": plan_a_id,
            "use_personal_context": True,
            "personal_context_consent": True,
        },
    )
    assert idor_res.status_code == 404

    # General question by Student B (with consent for personal context, zero personal plans of B)
    # MUST NOT contain Student A's secret course or Student B's email/PII
    ok_res = await client.post(
        "/api/v1/ai/chat",
        headers=headers_b,
        json={
            "message": "كيف أبدأ في تخصصي؟",
            "major_slug_or_id": "cs-ai-test",
            "use_personal_context": True,
            "personal_context_consent": True,
        },
    )
    assert ok_res.status_code == 200
    sent_prompt = mock_provider.calls[-1].messages[-1].content
    assert "SECRET999" not in sent_prompt
    assert "SECRET STUDENT A COURSE" not in sent_prompt
    assert "ai_stu_b@example.com" not in sent_prompt
    assert "<ATHAR_DATA>" in sent_prompt


@pytest.mark.asyncio
async def test_ai_context_skill_gap_roadmap_and_study_plan_endpoints(client, admin_user, test_db, monkeypatch):
    mock_provider = _RecordingMockProvider("تحليل متكامل مبني على بيانات أثَر.")
    _enable_mock_ai(monkeypatch, mock_provider)

    # Register & login student
    await client.post(
        "/api/v1/auth/register",
        json={"email": "gap@example.com", "password": "StudentPass123!", "full_name": "سارة"},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "gap@example.com", "password": "StudentPass123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Seed realistic DB catalog + student's plan + 1 verified practical evidence
    async with test_db() as db:
        from datetime import date, datetime, timezone
        from decimal import Decimal
        from app.modules.auth.models import User

        stu = (await db.execute(select(User).where(User.email == "gap@example.com"))).scalar_one()
        univ = University(
            code="AI-U",
            name_ar="جامعة الاختبار",
            name_en="Test U",
            normalized_name="test u",
            country="SA",
        )
        major = Major(
            slug="information-technology",
            name_ar="تقنية المعلومات",
            name_en="Information Technology",
            normalized_name="information technology",
            description_ar="تخصص تقنية المعلومات.",
        )
        db.add_all([univ, major])
        await db.flush()

        ref_plan = ReferencePlan(
            major_id=major.id,
            university_id=univ.id,
            plan_scope="university_specific",
            university_name_display=univ.name_ar,
            title_ar="خطة تقنية المعلومات المرجعية",
            version="2026",
            total_credits=6,
            mandatory_credits_required=6,
            elective_credits_required=0,
            source_title="دليل الخطة",
            source_url="https://example.edu/plan.pdf",
            academic_year="2025-2026",
            collected_at=date(2026, 1, 1),
            collected_by_user_id=admin_user.id,
            verification_status="verified",
            reviewed_by_user_id=admin_user.id,
            reviewed_at=datetime.now(timezone.utc),
            is_published=True,
        )
        course = Course(
            university_id=univ.id,
            code="IT302",
            title_ar="أمن المعلومات",
            title_en="InfoSec",
            normalized_code="IT302",
            normalized_title="infosec",
            credit_hours=Decimal("3"),
            theory_hours=Decimal("2"),
            practical_hours=Decimal("1"),
            level=5,
        )
        s_net = Skill(
            slug="net-sec",
            name_ar="أمن الشبكات",
            name_en="Network Security",
            normalized_name="network security",
            category="networking",
            description_ar="حماية الشبكات",
        )
        s_app = Skill(
            slug="app-sec",
            name_ar="أمن التطبيقات",
            name_en="AppSec",
            normalized_name="appsec",
            category="security",
            description_ar="تأمين التطبيقات",
        )
        cp = CareerPath(
            major_id=major.id,
            slug="network-security-analyst",
            title_ar="محلل أمن شبكات",
            title_en="Network Security Analyst",
            normalized_name="network security analyst",
            description_ar="مسار أمن الشبكات والتطبيقات.",
        )
        db.add_all([ref_plan, course, s_net, s_app, cp])
        await db.flush()

        db.add(
            ReferencePlanCourse(
                reference_plan_id=ref_plan.id,
                course_id=course.id,
                requirement_type="mandatory",
                recommended_semester=5,
            )
        )
        db.add(
            CourseSkillMapping(
                course_id=course.id,
                skill_id=s_net.id,
                curriculum_coverage_type="both",
                coverage_depth="intermediate",
                evidence_note="مقرر أمن المعلومات",
            )
        )
        db.add_all([
            CareerPathSkill(
                career_path_id=cp.id,
                skill_id=s_net.id,
                priority="core",
                requires_practical_mastery=True,
                required_rubric_level="applied",
            ),
            CareerPathSkill(
                career_path_id=cp.id,
                skill_id=s_app.id,
                priority="preferred",
                requires_practical_mastery=True,
                required_rubric_level="applied",
            ),
        ])
        rubric = PracticalRubricCriterion(
            skill_id=s_net.id,
            title_ar="معيار أمن الشبكات",
            criterion_description_ar="تحليل حزم",
            minimum_passing_evidence="تقرير PCAP",
        )
        lr = LearningResource(
            title_ar="مختبر OWASP",
            url="https://owasp.org",
            provider="OWASP",
            resource_type="lab",
            language="en",
            is_free=True,
        )
        db.add_all([rubric, lr])
        await db.flush()
        db.add(
            SkillResource(
                skill_id=s_app.id,
                learning_resource_id=lr.id,
                addresses_theoretical=False,
                addresses_practical=True,
            )
        )
        db.add(
            StudentPracticalEvidence(
                student_id=stu.id,
                skill_id=s_net.id,
                rubric_criterion_id=rubric.id,
                evidence_type="practical_exam",
                title_ar="اختبار عملي",
                artifact_url_or_ref="https://example.org/cert",
                verification_status="verified",
                verified_by_user_id=admin_user.id,
                verified_at=datetime.now(timezone.utc),
            )
        )
        up = UploadedPlan(
            student_id=stu.id,
            major_id=major.id,
            storage_key="plans/stu/p.pdf",
            original_filename="my_it_plan.pdf",
            file_hash_sha256="a" * 64,
            file_size_bytes=500,
            extraction_status="extracted",
        )
        db.add(up)
        await db.flush()
        db.add(
            ExtractedCourse(
                uploaded_plan_id=up.id,
                raw_code="IT302",
                raw_title="أمن المعلومات",
                raw_status="passed",
                source_page=1,
                source_snippet="IT302",
                student_verified=True,
            )
        )
        await db.commit()
        plan_id = str(up.id)

    # 1. Skill gap analysis
    gap_res = await client.post(
        "/api/v1/ai/skill-gap-analysis",
        headers=headers,
        json={
            "major_slug_or_id": "information-technology",
            "career_path_slug_or_id": "network-security-analyst",
            "use_personal_context": True,
            "personal_context_consent": True,
        },
    )
    assert gap_res.status_code == 200
    gap_body = gap_res.json()
    assert gap_body["grounding_mode"] == "athar_data"
    assert gap_body["context_summary"]["has_verified_reference_plan"] is True
    assert gap_body["context_summary"]["verified_courses_count"] == 1
    assert gap_body["context_summary"]["evidenced_skills_count"] == 1
    breakdown = gap_body["skill_gap_breakdown"]
    assert [s["name_ar"] for s in breakdown["evidenced_skills"]] == ["أمن الشبكات"]
    assert [s["name_ar"] for s in breakdown["missing_or_unverified_skills"]] == ["أمن التطبيقات"]
    assert len(breakdown["recommended_resources"]) == 1

    # 2. Study advice
    adv_res = await client.post(
        "/api/v1/ai/study-advice",
        headers=headers,
        json={
            "major_slug_or_id": "information-technology",
            "use_personal_context": True,
            "personal_context_consent": True,
        },
    )
    assert adv_res.status_code == 200
    assert adv_res.json()["mode"] == "study_advice"

    # 3. Learning roadmap
    road_res = await client.post(
        "/api/v1/ai/learning-roadmap",
        headers=headers,
        json={
            "major_slug_or_id": "information-technology",
            "career_path_slug_or_id": "network-security-analyst",
            "current_level": "intermediate",
            "weekly_hours": 8,
            "target_months": 6,
            "use_personal_context": False,
        },
    )
    assert road_res.status_code == 200
    assert road_res.json()["mode"] == "learning_roadmap"
    assert "تقديرات" in road_res.json()["disclaimer_ar"] or "إرشادات" in road_res.json()["disclaimer_ar"]

    # 4. Explain study plan
    exp_res = await client.post(
        "/api/v1/ai/explain-study-plan",
        headers=headers,
        json={
            "uploaded_plan_id": plan_id,
            "question": "ما أهم مقررات خطتي؟",
            "use_personal_context": True,
            "personal_context_consent": True,
        },
    )
    assert exp_res.status_code == 200
    assert exp_res.json()["mode"] == "explain_study_plan"


@pytest.mark.asyncio
async def test_ai_rate_limit_and_input_length(client, monkeypatch):
    mock_provider = _RecordingMockProvider("ok")
    cfg = Settings(
        _env_file=None,
        ai_enabled=True,
        ai_provider="gemini",
        gemini_api_key="fake-key",
        ai_rate_limit_per_minute=2,
        ai_max_input_chars=20,
    )
    monkeypatch.setattr(ai_service, "_cfg", cfg)
    monkeypatch.setattr(ai_service, "_provider_factory", lambda _c: mock_provider)

    await client.post(
        "/api/v1/auth/register",
        json={"email": "rl@example.com", "password": "StudentPass123!", "full_name": "طالب حد"},
    )
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "rl@example.com", "password": "StudentPass123!"},
    )
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Too long input -> 422
    too_long = await client.post(
        "/api/v1/ai/chat",
        headers=headers,
        json={"message": "a" * 25},
    )
    assert too_long.status_code == 422
    assert too_long.json()["error"]["code"] == "AI_INPUT_TOO_LONG"

    # First 2 succeed, 3rd triggers 429
    for _ in range(2):
        res = await client.post("/api/v1/ai/chat", headers=headers, json={"message": "مرحبا"})
        assert res.status_code == 200

    limited = await client.post("/api/v1/ai/chat", headers=headers, json={"message": "ثالث"})
    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "AI_RATE_LIMITED"


@pytest.mark.asyncio
async def test_gemini_and_openai_provider_http_handling(monkeypatch):
    # 1. GeminiProvider sends x-goog-api-key header (never in URL) and handles transient 503 retry
    attempts = {"count": 0}

    class _FakeGeminiClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, headers=None, json=None):
            attempts["count"] += 1
            assert "?key=" not in url
            assert url.endswith("/v1beta/models/gemini-3.5-flash-lite:generateContent")
            assert headers["x-goog-api-key"] == "secret-g-key"
            if attempts["count"] == 1:
                return httpx.Response(503, json={"error": "busy"})
            return httpx.Response(
                200,
                json={
                    "candidates": [{"content": {"parts": [{"text": "إجابة Gemini"}]}}],
                    "usageMetadata": {"promptTokenCount": 12, "candidatesTokenCount": 8},
                },
            )

    monkeypatch.setattr(httpx, "AsyncClient", _FakeGeminiClient)
    gp = GeminiProvider(api_key="secret-g-key", model="gemini-3.5-flash-lite", max_retries=1)
    res = await gp.generate(LLMRequest(system_prompt="sys", messages=[]))
    assert res.text == "إجابة Gemini"
    assert res.model == "gemini-3.5-flash-lite"
    assert attempts["count"] == 2

    # 2. Timeout raises AIProviderTimeoutError
    class _TimeoutClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, *_args, **_kwargs):
            raise httpx.ReadTimeout("timed out")

    monkeypatch.setattr(httpx, "AsyncClient", _TimeoutClient)
    from app.modules.ai.exceptions import AIInvalidResponseError, AIProviderTimeoutError

    gp_no_retry = GeminiProvider(api_key="secret-g-key", model="gemini-3.5-flash-lite", max_retries=0)
    with pytest.raises(AIProviderTimeoutError):
        await gp_no_retry.generate(LLMRequest(system_prompt="sys", messages=[]))

    # 3. OpenAIProvider handles invalid/empty response safely
    class _BadOpenAIClient:
        def __init__(self, **_kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, headers=None, json=None):
            assert headers["Authorization"] == "Bearer secret-o-key"
            return httpx.Response(200, json={"choices": [{"message": {"content": ""}}]})

    monkeypatch.setattr(httpx, "AsyncClient", _BadOpenAIClient)
    op = OpenAIProvider(api_key="secret-o-key", model="gpt-4o-mini", max_retries=0)
    with pytest.raises(AIInvalidResponseError):
        await op.generate(LLMRequest(system_prompt="sys", messages=[]))
