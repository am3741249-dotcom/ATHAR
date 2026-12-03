import argparse
import asyncio
import getpass
import os
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select

from app.core.normalization import normalize_course_code, normalize_text
from app.core.security import hash_password
from app.db.session import AsyncSessionLocal, engine
from app.modules.auth.models import AuditLog, User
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
    PracticalRubricCriterion,
    Skill,
    SkillResource,
)


async def create_admin(email: str, full_name: str) -> None:
    password = os.environ.get("ATHAR_ADMIN_PASSWORD")
    if not password:
        password = getpass.getpass("أدخل كلمة مرور المدير (10 أحرف على الأقل): ")
        confirm = getpass.getpass("تأكيد كلمة المرور: ")
        if password != confirm:
            raise SystemExit("خطأ: كلمتا المرور غير متطابقتين.")
    if len(password) < 10:
        raise SystemExit("خطأ: كلمة مرور المدير يجب أن لا تقل عن 10 أحرف.")

    async with AsyncSessionLocal() as db:
        existing = (
            await db.execute(select(User).where(User.email == email.lower()))
        ).scalar_one_or_none()
        if existing:
            raise SystemExit(f"المستخدم {email} موجود مسبقًا.")

        admin = User(
            email=email.lower(),
            password_hash=hash_password(password),
            full_name=full_name.strip(),
            role="admin",
            is_active=True,
        )
        db.add(admin)
        await db.flush()
        db.add(
            AuditLog(
                actor_user_id=admin.id,
                action="cli_create_admin",
                entity_type="user",
                entity_id=admin.id,
                diff_json={"email": admin.email},
            )
        )
        await db.commit()
        print(f"تم إنشاء حساب المدير بنجاح: {admin.email}")


CORE_ACADEMIC_MAJORS = [
    {
        "slug": "information-technology",
        "name_ar": "تقنية المعلومات [تخصص البداية - بيانات مرجعية تجريبية]",
        "name_en": "Information Technology",
        "normalized_source": "تقنية المعلومات Information Technology IT",
        "description_ar": (
            "تخصص تقنية المعلومات يجمع بين البرمجة، الشبكات، قواعد البيانات، أمن المعلومات، "
            "والحوسبة السحابية. (ملاحظة: الخطة المعروضة هنا بيانات تجريبية مُعلّمة للعرض والتحقق الوظيفي فقط وليست خطة جامعة رسمية)."
        ),
        "is_demo": True,
    },
    {
        "slug": "computer-science",
        "name_ar": "علوم الحاسوب",
        "name_en": "Computer Science",
        "normalized_source": "علوم الحاسوب علوم الحاسب Computer Science CS",
        "description_ar": (
            "تخصص يركّز على الأسس النظرية والعملية للحوسبة، الخوارزميات، هياكل البيانات، أنظمة التشغيل، "
            "وهندسة البرمجيات. (ملاحظة: يمكن إضافة الخطط الجامعية الرسمية المعتمدة لهذا التخصص من لوحة الإدارة)."
        ),
        "is_demo": False,
    },
    {
        "slug": "business-administration",
        "name_ar": "إدارة الأعمال",
        "name_en": "Business Administration",
        "normalized_source": "إدارة الأعمال Business Administration Management",
        "description_ar": (
            "تخصص يؤهل الطلبة في الإدارة الاستراتيجية، تحليل الأعمال، التسويق الرقمي، المحاسبة والتمويل، "
            "وإدارة العمليات والموارد البشرية. (ملاحظة: يمكن إضافة الخطط الجامعية الرسمية المعتمدة لهذا التخصص من لوحة الإدارة)."
        ),
        "is_demo": False,
    },
    {
        "slug": "artificial-intelligence",
        "name_ar": "الذكاء الاصطناعي",
        "name_en": "Artificial Intelligence",
        "normalized_source": "الذكاء الاصطناعي Artificial Intelligence AI Machine Learning",
        "description_ar": (
            "تخصص يركّز على تعلم الآلة، الشبكات العصبية العميقة، معالجة اللغات الطبيعية، الرؤية الحاسوبية، "
            "وعلم البيانات وأخلاقيات الذكاء الاصطناعي. (ملاحظة: يمكن إضافة الخطط الجامعية الرسمية المعتمدة لهذا التخصص من لوحة الإدارة)."
        ),
        "is_demo": False,
    },
]


async def seed_demo() -> None:
    """Idempotently ensure the 4 core academic majors exist and seed IT demo curriculum data."""
    async with AsyncSessionLocal() as db:
        admin = (
            await db.execute(select(User).where(User.role == "admin").limit(1))
        ).scalar_one_or_none()
        if not admin:
            raise SystemExit(
                "يجب إنشاء حساب مدير أولاً عبر: python -m app.cli create-admin --email ... --name ..."
            )

        majors_by_slug: dict[str, Major] = {}
        created_majors: list[str] = []
        existing_majors: list[str] = []

        for spec in CORE_ACADEMIC_MAJORS:
            existing = (
                await db.execute(select(Major).where(Major.slug == spec["slug"]))
            ).scalar_one_or_none()
            if existing:
                majors_by_slug[spec["slug"]] = existing
                existing_majors.append(spec["slug"])
            else:
                new_major = Major(
                    slug=spec["slug"],
                    name_ar=spec["name_ar"],
                    name_en=spec["name_en"],
                    normalized_name=normalize_text(spec["normalized_source"]),
                    description_ar=spec["description_ar"],
                    is_demo=bool(spec["is_demo"]),
                    is_active=True,
                )
                db.add(new_major)
                await db.flush()
                majors_by_slug[spec["slug"]] = new_major
                created_majors.append(spec["slug"])

        major = majors_by_slug["information-technology"]
        existing_it_plan = (
            await db.execute(
                select(ReferencePlan).where(ReferencePlan.major_id == major.id).limit(1)
            )
        ).scalar_one_or_none()

        if existing_it_plan:
            await db.commit()
            print(
                f"تم التحقق من التخصصات الأربعة بنجاح. مضاف حديثًا: {created_majors or 'لا يوجد'} | موجود مسبقًا: {existing_majors}"
            )
            return

        univ = (
            await db.execute(select(University).where(University.code == "DEMO-UNIV"))
        ).scalar_one_or_none()
        if not univ:
            univ = University(
                code="DEMO-UNIV",
                name_ar="جامعة نموذجية تجريبية [بيانات تجريبية للعرض فقط]",
                name_en="Demo University [NON-OFFICIAL DEMO DATA]",
                normalized_name=normalize_text("جامعة نموذجية تجريبية Demo University"),
                country="SA",
                official_website="https://example.edu.invalid",
                is_demo=True,
                is_active=True,
            )
            db.add(univ)
            await db.flush()

        ref_plan = ReferencePlan(
            major_id=major.id,
            university_id=univ.id,
            plan_scope="university_specific",
            university_name_display=univ.name_ar,
            title_ar="خطة تقنية المعلومات المرجعية التجريبية [للعرض فقط — ليست وثيقة رسمية]",
            version="DEMO-2025.1",
            total_credits=24,
            mandatory_credits_required=18,
            elective_credits_required=6,
            source_title="[بيانات تجريبية] نموذج هيكلي لخطة تقنية المعلومات للتحقق التقني",
            source_document_ref="demo://athar/it-demo-curriculum-v1",
            academic_year="2025-2026",
            collected_at=date(2026, 1, 15),
            collected_by_user_id=admin.id,
            verification_status="verified",
            reviewed_by_user_id=admin.id,
            reviewed_at=datetime.now(timezone.utc),
            review_notes="معتمدة كبيانات تجريبية معلّمة لاختبار المنصة فقط.",
            is_published=True,
            is_demo=True,
        )
        db.add(ref_plan)
        await db.flush()

        courses_spec = [
            ("IT101", "مقدمة في البرمجة", "Introduction to Programming", 3, 2, 1, 1, "mandatory"),
            ("IT102", "هياكل البيانات والخوارزميات", "Data Structures and Algorithms", 3, 2, 1, 2, "mandatory"),
            ("IT201", "قواعد البيانات", "Database Systems", 3, 2, 1, 3, "mandatory"),
            ("IT202", "شبكات الحاسب", "Computer Networks", 3, 3, 0, 4, "mandatory"),
            ("IT301", "تطوير تطبيقات الويب", "Web Application Development", 3, 1, 2, 5, "mandatory"),
            ("IT302", "مبادئ أمن المعلومات", "Information Security Principles", 3, 3, 0, 6, "mandatory"),
            ("IT401", "الحوسبة السحابية", "Cloud Computing", 3, 2, 1, 7, "elective"),
            ("IT402", "اختبار البرمجيات وضمان الجودة", "Software Testing and QA", 3, 2, 1, 8, "elective"),
        ]
        course_objs: dict[str, Course] = {}
        for code, ar, en, cr, th, pr, lvl, req_type in courses_spec:
            c = Course(
                university_id=univ.id,
                code=code,
                normalized_code=normalize_course_code(code),
                title_ar=ar,
                title_en=en,
                normalized_title=normalize_text(f"{ar} {en}"),
                description_ar=f"وصف تجريبي لمقرر {ar} ({code}).",
                credit_hours=Decimal(str(cr)),
                theory_hours=Decimal(str(th)),
                practical_hours=Decimal(str(pr)),
                level=lvl,
                is_demo=True,
            )
            db.add(c)
            await db.flush()
            course_objs[code] = c
            db.add(
                ReferencePlanCourse(
                    reference_plan_id=ref_plan.id,
                    course_id=c.id,
                    requirement_type=req_type,
                    recommended_semester=lvl,
                )
            )
            db.add(
                LearningOutcome(
                    course_id=c.id,
                    code=f"{code}-LO1",
                    description_ar=f"فهم وتطبيق المفاهيم الأساسية في {ar}",
                    bloom_level="apply",
                    outcome_domain="both" if pr > 0 else "theoretical",
                )
            )

        skills_spec = [
            ("python-programming", "البرمجة بلغة بايثون والخوارزميات", "Programming & Algorithms", "software"),
            ("relational-databases", "تصميم وإدارة قواعد البيانات", "Relational Databases & SQL", "data"),
            ("web-engineering", "هندسة وتطوير تطبيقات الويب", "Web Application Engineering", "software"),
            ("network-fundamentals", "أساسيات الشبكات والبروتوكولات", "Computer Networking Fundamentals", "networking"),
            ("cybersecurity-basics", "مبادئ أمن المعلومات والحماية", "Information Security Fundamentals", "security"),
            ("cloud-deployment", "نشر وإدارة الخدمات السحابية", "Cloud Deployment & Operations", "cloud"),
        ]
        skill_objs: dict[str, Skill] = {}
        for slug, ar, en, cat in skills_spec:
            s = Skill(
                slug=slug,
                name_ar=ar,
                name_en=en,
                normalized_name=normalize_text(f"{ar} {en}"),
                category=cat,
                description_ar=f"مهارة أساسية في تقنية المعلومات: {ar}.",
            )
            db.add(s)
            await db.flush()
            skill_objs[slug] = s
            db.add(
                PracticalRubricCriterion(
                    skill_id=s.id,
                    title_ar=f"معيار الإتقان العملي لمهارة {ar}",
                    criterion_description_ar="تقديم مشروع تطبيقي موثق أو اجتياز اختبار عملي وفق قائمة تحقق محددة.",
                    minimum_passing_evidence="رابط مستودع برمجي أو تقرير اختبار عملي مُقيَّم بدرجة لا تقل عن 75%.",
                )
            )

        mappings = [
            ("IT101", "python-programming", "both", "introductory", "تغطية نظرية وتطبيق معمل برمجة"),
            ("IT102", "python-programming", "both", "intermediate", "تطبيق هياكل البيانات عمليًا"),
            ("IT201", "relational-databases", "both", "intermediate", "تصميم مخططات SQL وتطبيق معمل"),
            ("IT202", "network-fundamentals", "theoretical_only", "intermediate", "مقرر نظري بدون ساعات معمل"),
            ("IT301", "web-engineering", "both", "advanced", "مشروع وتطبيقات ويب عملية"),
            ("IT302", "cybersecurity-basics", "theoretical_only", "intermediate", "مقرر نظري في مبادئ الأمن"),
            ("IT401", "cloud-deployment", "both", "intermediate", "نشر عملي في السحابة"),
        ]
        for c_code, s_slug, cov_type, depth, note in mappings:
            db.add(
                CourseSkillMapping(
                    course_id=course_objs[c_code].id,
                    skill_id=skill_objs[s_slug].id,
                    curriculum_coverage_type=cov_type,
                    coverage_depth=depth,
                    evidence_note=note,
                )
            )

        cp_web = CareerPath(
            major_id=major.id,
            slug="full-stack-web-engineer",
            title_ar="مهندس تطبيقات الويب المتكاملة [بيانات تجريبية]",
            title_en="Full-Stack Web Engineer",
            normalized_name=normalize_text("مهندس تطبيقات الويب Full-Stack Web Engineer"),
            description_ar="مسار مهني يركز على تطوير واجهات الويب، الخوادم، قواعد البيانات، وأمن التطبيقات.",
            is_demo=True,
        )
        cp_sec = CareerPath(
            major_id=major.id,
            slug="network-security-analyst",
            title_ar="محلل شبكات وأمن معلومات [بيانات تجريبية]",
            title_en="Network & Security Analyst",
            normalized_name=normalize_text("محلل شبكات وأمن معلومات Network Security Analyst"),
            description_ar="مسار مهني يركز على الشبكات، حماية الأنظمة، والنشر السحابي الآمن.",
            is_demo=True,
        )
        db.add_all([cp_web, cp_sec])
        await db.flush()

        for s_slug, prio in [
            ("python-programming", "core"),
            ("relational-databases", "core"),
            ("web-engineering", "core"),
            ("cybersecurity-basics", "preferred"),
            ("cloud-deployment", "preferred"),
        ]:
            db.add(
                CareerPathSkill(
                    career_path_id=cp_web.id,
                    skill_id=skill_objs[s_slug].id,
                    priority=prio,
                    requires_practical_mastery=True,
                    required_rubric_level="applied",
                )
            )

        for s_slug, prio in [
            ("network-fundamentals", "core"),
            ("cybersecurity-basics", "core"),
            ("cloud-deployment", "preferred"),
            ("python-programming", "preferred"),
        ]:
            db.add(
                CareerPathSkill(
                    career_path_id=cp_sec.id,
                    skill_id=skill_objs[s_slug].id,
                    priority=prio,
                    requires_practical_mastery=True,
                    required_rubric_level="applied",
                )
            )

        resources = [
            (
                "cybersecurity-basics",
                "مختبرات أمن تطبيقات الويب العملية (OWASP)",
                "https://owasp.org/www-project-web-security-testing-guide/",
                "OWASP",
                "lab",
                "en",
                True,
                False,
                True,
            ),
            (
                "network-fundamentals",
                "دورة أساسيات الشبكات والتطبيق العملي على تحليل الحزم",
                "https://www.netacad.com/",
                "Cisco Networking Academy",
                "lab",
                "en",
                True,
                True,
                True,
            ),
            (
                "cloud-deployment",
                "مشروع نشر تطبيق متكامل على بيئة سحابية",
                "https://roadmap.sh/devops",
                "roadmap.sh",
                "project",
                "en",
                True,
                False,
                True,
            ),
            (
                "web-engineering",
                "توثيق تطوير الويب الحديث (MDN)",
                "https://developer.mozilla.org/ar/",
                "MDN",
                "book",
                "ar",
                True,
                True,
                True,
            ),
        ]
        for s_slug, title, url, prov, rtype, lang, is_free, theo, prac in resources:
            lr = LearningResource(
                title_ar=title,
                url=url,
                provider=prov,
                resource_type=rtype,
                language=lang,
                is_free=is_free,
            )
            db.add(lr)
            await db.flush()
            db.add(
                SkillResource(
                    skill_id=skill_objs[s_slug].id,
                    learning_resource_id=lr.id,
                    addresses_theoretical=theo,
                    addresses_practical=prac,
                )
            )

        await db.commit()
        print("تم بذر البيانات التجريبية لتخصص تقنية المعلومات بنجاح (موسومة كبيانات تجريبية).")


def main() -> None:
    parser = argparse.ArgumentParser(description="ATHAR Administration CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_admin = sub.add_parser("create-admin", help="Create platform admin securely")
    p_admin.add_argument("--email", required=True)
    p_admin.add_argument("--name", required=True)

    sub.add_parser("seed-demo", help="Seed labeled demo IT data for evaluation")

    args = parser.parse_args()

    async def _run():
        try:
            if args.command == "create-admin":
                await create_admin(args.email, args.name)
            elif args.command == "seed-demo":
                await seed_demo()
        finally:
            await engine.dispose()

    asyncio.run(_run())


if __name__ == "__main__":
    main()
