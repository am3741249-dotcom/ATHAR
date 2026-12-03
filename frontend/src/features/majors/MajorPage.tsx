import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowRight,
  Award,
  BookOpen,
  Briefcase,
  CheckCircle2,
  Compass,
  ExternalLink,
  FileCheck2,
  FileUp,
  Layers,
  ShieldCheck,
  Sparkles,
  X,
} from 'lucide-react';
import { useEffect, useMemo, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  CourseItem,
  fetchLearningResources,
  fetchMajorDetail,
  fetchReferencePlanDetail,
  fetchSkills,
  resolveMajorTheme,
} from '../../shared/api/catalog';
import { CyberBackdrop } from '../../shared/components/CyberVisuals';
import { MajorIcon } from '../../shared/components/MajorIcon';
import { CybersecurityMajorPage } from './CybersecurityMajorPage';
import { getMajorIntroGuide } from './majorGuides';

interface PlanCourseView {
  id: string;
  requirementType: string | null;
  recommendedSemester: number | null;
  course: CourseItem;
}

const REQ_TYPE_LABEL: Record<string, string> = {
  mandatory: 'إجباري',
  elective: 'اختياري',
  general: 'متطلب عام',
};

const BLOOM_LABEL: Record<string, string> = {
  remember: 'التذكر',
  understand: 'الفهم',
  apply: 'التطبيق',
  analyze: 'التحليل',
  evaluate: 'التقييم',
  create: 'الابتكار',
};

export function MajorPage() {
  const { majorId = 'information-technology' } = useParams<{ majorId: string }>();

  if (majorId === 'cybersecurity' || majorId === 'cyber-security') {
    return <CybersecurityMajorPage />;
  }

  return <DynamicMajorPortal key={majorId} majorId={majorId} />;
}

function DynamicMajorPortal({ majorId }: { majorId: string }) {
  const [selectedPlanId, setSelectedPlanId] = useState<string>('');
  const [requirementFilter, setRequirementFilter] = useState<string>('all');
  const [selectedCourse, setSelectedCourse] = useState<PlanCourseView | null>(null);

  const majorDetailQuery = useQuery({
    queryKey: ['major', majorId],
    queryFn: () => fetchMajorDetail(majorId),
    retry: false,
  });

  const referencePlans = majorDetailQuery.data?.reference_plans ?? [];

  useEffect(() => {
    if (referencePlans.length > 0 && !selectedPlanId) {
      setSelectedPlanId(referencePlans[0].id);
    }
  }, [referencePlans, selectedPlanId]);

  const activePlanId = selectedPlanId || referencePlans[0]?.id || '';

  const planDetailQuery = useQuery({
    queryKey: ['reference-plan-detail', activePlanId],
    queryFn: () => fetchReferencePlanDetail(activePlanId),
    enabled: Boolean(activePlanId),
    retry: false,
  });

  const skillsQuery = useQuery({
    queryKey: ['skills'],
    queryFn: fetchSkills,
    retry: false,
  });

  const resourcesQuery = useQuery({
    queryKey: ['learning-resources'],
    queryFn: () => fetchLearningResources(),
    retry: false,
  });

  const data = majorDetailQuery.data;

  const groupedCourses = useMemo(() => {
    const planCourses: PlanCourseView[] = planDetailQuery.data?.courses?.length
      ? planDetailQuery.data.courses.map((rpc) => ({
          id: rpc.id,
          requirementType: rpc.requirement_type,
          recommendedSemester: rpc.recommended_semester,
          course: rpc.course,
        }))
      : (data?.featured_courses ?? []).map((c) => ({
          id: c.id,
          requirementType: null,
          recommendedSemester: null,
          course: c,
        }));

    const filtered = planCourses.filter(
      (item) => requirementFilter === 'all' || item.requirementType === requirementFilter,
    );

    const groups = new Map<string, { label: string; sortKey: number; items: PlanCourseView[] }>();
    for (const item of filtered) {
      let groupKey = 'unassigned';
      let label = 'مقررات التخصص';
      let sortKey = 999;

      if (item.recommendedSemester != null) {
        groupKey = `sem-${item.recommendedSemester}`;
        label = `الفصل الدراسي ${item.recommendedSemester}`;
        sortKey = item.recommendedSemester;
      } else if (item.course.level != null) {
        groupKey = `lvl-${item.course.level}`;
        label = `المستوى الأكاديمي ${item.course.level}`;
        sortKey = item.course.level;
      }

      const bucket = groups.get(groupKey) ?? { label, sortKey, items: [] };
      bucket.items.push(item);
      groups.set(groupKey, bucket);
    }

    return Array.from(groups.values()).sort((a, b) => a.sortKey - b.sortKey);
  }, [planDetailQuery.data, data?.featured_courses, requirementFilter]);

  if (majorDetailQuery.isLoading) {
    return (
      <div className="space-y-6">
        <div className="h-56 animate-pulse rounded-3xl border border-slate-800 bg-athar-navy/60" />
        <div className="h-72 animate-pulse rounded-2xl border border-slate-800 bg-athar-navy/50" />
      </div>
    );
  }

  if (majorDetailQuery.isError || !data) {
    return (
      <div className="space-y-4">
        <Link
          to="/majors"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan-300 hover:text-cyan-200"
        >
          <ArrowRight className="h-3.5 w-3.5" />
          <span>العودة إلى دليل التخصصات</span>
        </Link>
        <div className="rounded-2xl border border-amber-500/40 bg-amber-950/30 p-6 text-amber-200 space-y-2">
          <h1 className="text-lg font-bold">تعذر تحميل بيانات التخصص المطلوب</h1>
          <p className="text-sm">
            {majorDetailQuery.error instanceof Error
              ? majorDetailQuery.error.message
              : 'التخصص غير موجود أو تعذر الاتصال بالخادم.'}
          </p>
        </div>
      </div>
    );
  }

  const { major, reference_plans, career_paths, featured_courses, featured_skills } = data;
  const theme = resolveMajorTheme(major.slug, major.name_en, major.name_ar);
  const introGuide = getMajorIntroGuide(major.slug);
  const majorSkillIds = new Set(featured_skills.map((s) => s.id));

  const majorRubrics = (skillsQuery.data ?? [])
    .filter((s) => majorSkillIds.has(s.id))
    .flatMap((s) => (s.rubrics ?? []).map((r) => ({ ...r, skillNameAr: s.name_ar })));

  const majorResources = (resourcesQuery.data ?? []).filter((r) =>
    r.skill_ids.some((sid) => majorSkillIds.has(sid)),
  );

  const practicalCourses = featured_courses.filter((c) => Number(c.practical_hours) > 0);
  const distinctLearningObjectives = Array.from(
    new Set(
      featured_courses.flatMap((c) => (c.learning_outcomes ?? []).map((lo) => lo.description_ar)),
    ),
  ).slice(0, 4);

  return (
    <div className="space-y-10">
      <div>
        <Link
          to="/majors"
          className="inline-flex items-center gap-1.5 text-xs font-medium text-cyan-300 hover:text-cyan-200"
        >
          <ArrowRight className="h-3.5 w-3.5" />
          <span>العودة إلى دليل التخصصات والأمن السيبراني</span>
        </Link>
      </div>

      {major.is_demo && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-950/30 p-4 text-sm text-amber-200">
          <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400 mt-0.5" />
          <div>
            <strong>تنبيه موثوقية البيانات:</strong> البيانات المعروضة حاليًا موسومة كـ{' '}
            <span className="underline">بيانات تجريبية للعرض التقني فقط</span> وليست خطة جامعية رسمية معتمدة. يمكن للمدير إضافة الخطط الرسمية الموثقة من لوحة الإدارة.
          </div>
        </div>
      )}

      {/* A. Major Hero Section */}
      <section
        className={`relative overflow-hidden rounded-3xl border bg-gradient-to-bl ${theme.heroGradientClass} ${theme.borderClass} ${theme.glowClass} p-6 md:p-10`}
      >
        <CyberBackdrop variant="auth" />
        <div className="relative z-10 space-y-6">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-4">
              <div className={`flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl border ${theme.badgeClass}`}>
                <MajorIcon iconKey={theme.iconKey} className="h-7 w-7" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${theme.badgeClass}`}>
                    {theme.categoryAr}
                  </span>
                  <span className="font-mono text-xs text-athar-slate uppercase">{major.name_en}</span>
                </div>
                <h1 className="mt-2 text-2xl md:text-4xl font-bold text-white">{major.name_ar}</h1>
              </div>
            </div>

            <div className="flex flex-wrap gap-3">
              <a
                href="#study-plan-courses"
                className="rounded-xl border border-cyan-400/50 bg-cyan-500/10 px-4 py-2.5 text-sm font-semibold text-cyan-200 hover:bg-cyan-500/20"
              >
                استعراض المقررات
              </a>
              <Link
                to={`/study-plan?major=${major.id}`}
                className="inline-flex items-center gap-2 rounded-xl bg-athar-gold px-4 py-2.5 text-sm font-bold text-athar-black hover:bg-athar-goldSoft"
              >
                <FileUp className="h-4 w-4" />
                <span>تحليل خطتك في هذا التخصص</span>
              </Link>
            </div>
          </div>

          <p className="max-w-4xl text-sm md:text-base leading-relaxed text-slate-300">
            {major.description_ar}
          </p>

          <div className="grid gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-3.5">
              <div className="text-xs text-athar-slate">الخطط المرجعية</div>
              <div className="mt-1 text-xl font-bold text-white">{reference_plans.length}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-3.5">
              <div className="text-xs text-athar-slate">المقررات المسجلة</div>
              <div className="mt-1 text-xl font-bold text-cyan-300">{featured_courses.length}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-3.5">
              <div className="text-xs text-athar-slate">المهارات المستهدفة</div>
              <div className="mt-1 text-xl font-bold text-athar-gold">{featured_skills.length}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-3.5">
              <div className="text-xs text-athar-slate">المسارات المهنية</div>
              <div className="mt-1 text-xl font-bold text-emerald-300">{career_paths.length}</div>
            </div>
          </div>

          {distinctLearningObjectives.length > 0 && (
            <div className="rounded-2xl border border-slate-800/90 bg-athar-black/45 p-4 space-y-2">
              <h2 className="text-xs font-bold text-athar-goldSoft">أبرز نواتج التعلم في مقررات التخصص:</h2>
              <ul className="grid gap-1.5 sm:grid-cols-2 text-xs text-slate-300 list-disc list-inside">
                {distinctLearningObjectives.map((obj) => (
                  <li key={obj}>{obj}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </section>

      {/* Introductory Educational Guide: What Students Learn & Core Knowledge Areas */}
      {introGuide && (
        <section className="rounded-3xl border border-slate-800 bg-athar-navy/60 p-6 md:p-8 space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="flex items-center gap-2 text-xl font-bold text-white">
                <Compass className="h-5 w-5 text-cyan-300" />
                <span>ماذا تتعلم في تخصص {major.name_ar}؟</span>
              </h2>
              <p className="mt-1 text-xs text-athar-slate">{introGuide.taglineAr}</p>
            </div>
            <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/35 bg-amber-950/50 px-3 py-1 text-[11px] text-amber-200">
              <Sparkles className="h-3.5 w-3.5" />
              دليل تعريفي تعليمي — ليس منهجًا جامعيًا رسميًا
            </span>
          </div>

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="rounded-2xl border border-slate-800 bg-athar-black/45 p-5 space-y-3 lg:col-span-5">
              <h3 className="text-sm font-bold text-athar-gold">محاور التعلم الأساسية</h3>
              <ul className="space-y-2 text-xs leading-relaxed text-slate-300 list-disc list-inside">
                {introGuide.whatYouLearn.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            </div>

            <div className="grid gap-3 sm:grid-cols-3 lg:col-span-7">
              {introGuide.coreKnowledgeAreas.map((area) => (
                <div
                  key={area.title}
                  className="rounded-2xl border border-slate-800 bg-athar-black/45 p-4 space-y-1.5"
                >
                  <h3 className="text-sm font-bold text-cyan-300">{area.title}</h3>
                  <p className="text-xs leading-relaxed text-slate-300">{area.summary}</p>
                </div>
              ))}
            </div>
          </div>
        </section>
      )}

      {/* B. Academic Study Plan & Reference Plans (Actual API Data Only) */}
      <section id="study-plan-courses" className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-xl font-bold text-athar-gold">
            <FileCheck2 className="h-5 w-5" />
            <span>الخطة الدراسية والمقررات ({reference_plans.length} خطة مرجعية)</span>
          </h2>

          <div className="flex flex-wrap items-center gap-2">
            {reference_plans.length > 1 && (
              <select
                aria-label="اختيار الخطة المرجعية"
                value={activePlanId}
                onChange={(e) => setSelectedPlanId(e.target.value)}
                className="rounded-xl border border-slate-700 bg-athar-navy px-3 py-1.5 text-xs text-white"
              >
                {reference_plans.map((rp) => (
                  <option key={rp.id} value={rp.id}>
                    {rp.title_ar} ({rp.academic_year})
                  </option>
                ))}
              </select>
            )}

            {groupedCourses.length > 0 && (
              <select
                aria-label="تصفية نوع المتطلب"
                value={requirementFilter}
                onChange={(e) => setRequirementFilter(e.target.value)}
                className="rounded-xl border border-slate-700 bg-athar-navy px-3 py-1.5 text-xs text-white"
              >
                <option value="all">جميع المتطلبات</option>
                <option value="mandatory">إجباري</option>
                <option value="elective">اختياري</option>
                <option value="general">متطلب عام</option>
              </select>
            )}
          </div>
        </div>

        {reference_plans.length === 0 ? (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/40 p-5 space-y-2 text-sm text-slate-300">
            <p className="font-semibold text-white">
              لا توجد خطط مرجعية أو مقررات جامعية منشورة لهذا التخصص في قاعدة البيانات بعد.
            </p>
            <p className="text-xs text-athar-slate">
              حرصًا على الدقة الأكاديمية، لا تعرض المنصة رموز مقررات أو ساعات معتمدة غير موثقة. يمكنك رفع خطتك الجامعية بصيغة PDF لتحليلها مباشرة أو متابعة التخصص بعد اعتماد خطته المرجعية.
            </p>
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {reference_plans.map((rp) => (
              <div
                key={rp.id}
                className={`rounded-2xl border p-5 space-y-2 ${
                  rp.id === activePlanId
                    ? 'border-athar-gold/50 bg-athar-navy/80'
                    : 'border-slate-800 bg-athar-navy/50'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-bold text-white">{rp.title_ar}</h3>
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-950/70 border border-emerald-500/40 px-2.5 py-0.5 text-xs text-emerald-300">
                    <CheckCircle2 className="h-3.5 w-3.5" /> موثقة ({rp.academic_year})
                  </span>
                </div>
                <p className="text-xs text-athar-goldSoft">{rp.university_name_display}</p>
                <p className="text-xs text-slate-300">
                  الإجمالي: {rp.total_credits} ساعة (إجباري: {rp.mandatory_credits_required} | اختياري: {rp.elective_credits_required})
                </p>
                <div className="pt-2 border-t border-slate-800/80 text-xs text-athar-slate flex flex-wrap gap-x-4 gap-y-1">
                  <span>المصدر: {rp.source_title}</span>
                  <span>تاريخ الجمع: {rp.collected_at}</span>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Courses Grouped by Semester / Academic Level */}
        {planDetailQuery.isLoading ? (
          <div className="h-40 animate-pulse rounded-2xl border border-slate-800 bg-athar-navy/40" />
        ) : reference_plans.length > 0 && groupedCourses.length === 0 ? (
          <div className="rounded-xl border border-slate-800 bg-athar-navy/40 p-5 text-sm text-athar-slate">
            لا توجد مقررات مطابقة لهذا الفلتر في الخطة الحالية.
          </div>
        ) : (
          <div className="space-y-6">
            {groupedCourses.map((group) => (
              <div key={group.label} className="space-y-3">
                <h3 className="flex items-center gap-2 text-sm font-bold text-cyan-300">
                  <Layers className="h-4 w-4" />
                  <span>{group.label}</span>
                  <span className="text-xs font-normal text-athar-slate">({group.items.length} مقرر)</span>
                </h3>
                <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                  {group.items.map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setSelectedCourse(item)}
                      className="text-right rounded-2xl border border-slate-800 bg-athar-navy/65 p-4 transition hover:-translate-y-0.5 hover:border-cyan-400/50"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-xs font-bold text-athar-gold">{item.course.code}</span>
                        <div className="flex items-center gap-1.5">
                          {item.requirementType && (
                            <span className="rounded-full border border-slate-700 bg-athar-black/60 px-2 py-0.5 text-[10px] text-slate-300">
                              {REQ_TYPE_LABEL[item.requirementType] ?? item.requirementType}
                            </span>
                          )}
                          <span className="rounded-full bg-cyan-500/10 px-2 py-0.5 text-[10px] text-cyan-200">
                            {item.course.credit_hours} ساعات
                          </span>
                        </div>
                      </div>
                      <h4 className="mt-2 font-bold text-sm text-white">{item.course.title_ar}</h4>
                      {item.course.title_en && (
                        <p className="text-[11px] text-athar-slate">{item.course.title_en}</p>
                      )}
                      <div className="mt-3 flex items-center justify-between text-[11px] text-athar-slate">
                        <span>
                          نظري {item.course.theory_hours} • عملي {item.course.practical_hours}
                        </span>
                        <span className="text-cyan-300">عرض التفاصيل ←</span>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* D. Skills */}
      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <Award className="h-5 w-5" />
          <span>المهارات التقنية والمهنية ({featured_skills.length} مهارة مسجلة في النظام)</span>
        </h2>
        {featured_skills.length > 0 && (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {featured_skills.map((s) => (
              <div key={s.id} className="rounded-xl border border-slate-800 bg-athar-navy/60 p-4 space-y-1">
                <div className="font-bold text-sm text-white">{s.name_ar}</div>
                <div className="font-mono text-[11px] text-cyan-300/80">{s.name_en}</div>
                {s.description_ar && <p className="text-xs text-slate-300 pt-1">{s.description_ar}</p>}
              </div>
            ))}
          </div>
        )}
        {introGuide && (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/45 p-5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-bold text-cyan-300">مهارات عملية استرشادية في التخصص</h3>
              <span className="text-[11px] text-amber-200/90">إرشاد تعليمي عام</span>
            </div>
            <ul className="grid gap-2 sm:grid-cols-2 text-xs text-slate-300 list-disc list-inside">
              {introGuide.practicalSkills.map((sk) => (
                <li key={sk}>{sk}</li>
              ))}
            </ul>
          </div>
        )}
      </section>

      {/* E & F. Career Paths & Professional Opportunities */}
      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <Briefcase className="h-5 w-5" />
          <span>المسارات والفرص المهنية ({career_paths.length} مسار مسجل في النظام)</span>
        </h2>
        {career_paths.length > 0 && (
          <div className="grid gap-4 md:grid-cols-2">
            {career_paths.map((cp) => (
              <Link
                key={cp.id}
                to={`/career-paths/${cp.slug}`}
                className="group block rounded-2xl border border-slate-800 bg-athar-navy/60 p-5 hover:border-cyan-400/50 transition"
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-bold text-white group-hover:text-cyan-200">{cp.title_ar}</h3>
                  <span className="text-xs text-cyan-300">استعراض المسار ←</span>
                </div>
                <p className="text-xs font-mono text-athar-goldSoft mt-0.5">{cp.title_en}</p>
                <p className="mt-2 text-sm text-slate-300">{cp.description_ar}</p>
              </Link>
            ))}
          </div>
        )}
        {introGuide && (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/45 p-5 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-xs font-bold text-emerald-300">مجالات وفرص مهنية مرتبطة بالتخصص</h3>
              <span className="text-[11px] text-amber-200/90">أدوار مهنية استرشادية</span>
            </div>
            <div className="flex flex-wrap gap-2">
              {introGuide.careerOpportunities.map((role) => (
                <span
                  key={role}
                  className="rounded-lg border border-slate-700 bg-athar-black/50 px-3 py-1.5 text-xs text-slate-200"
                >
                  {role}
                </span>
              ))}
            </div>
          </div>
        )}
      </section>

      {/* G. Projects & Practical Learning */}
      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <ShieldCheck className="h-5 w-5" />
          <span>التعلم العملي والمشاريع المقترحة</span>
        </h2>
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/60 p-5 space-y-3">
            <h3 className="text-sm font-bold text-cyan-300">
              المقررات ذات الساعات العملية في النظام ({practicalCourses.length})
            </h3>
            {practicalCourses.length === 0 ? (
              <p className="text-xs text-athar-slate">لا توجد مقررات بساعات عملية مسجلة في الخطة حاليًا.</p>
            ) : (
              <ul className="space-y-2 text-xs text-slate-300">
                {practicalCourses.map((c) => (
                  <li key={c.id} className="flex items-center justify-between rounded-lg bg-athar-black/40 px-3 py-2">
                    <span>
                      <span className="font-mono text-athar-gold">{c.code}</span> — {c.title_ar}
                    </span>
                    <span className="text-emerald-300">{c.practical_hours} ساعة عملية</span>
                  </li>
                ))}
              </ul>
            )}

            {majorRubrics.length > 0 && (
              <div className="pt-3 border-t border-slate-800 space-y-2">
                <h4 className="text-xs font-bold text-emerald-300">معايير الإتقان العملي المرتبطة:</h4>
                <ul className="space-y-2 text-xs text-slate-300">
                  {majorRubrics.slice(0, 3).map((r) => (
                    <li key={r.id} className="rounded-lg bg-athar-black/40 p-3 space-y-1">
                      <div className="font-semibold text-white">{r.title_ar}</div>
                      <div className="text-athar-goldSoft">الإثبات المطلوب: {r.minimum_passing_evidence}</div>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </div>

          <div className="rounded-2xl border border-slate-800 bg-athar-navy/60 p-5 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h3 className="text-sm font-bold text-emerald-300">مشاريع تطبيقية مقترحة للمحفظة</h3>
              <span className="text-[11px] text-amber-200/90">أفكار مشاريع استرشادية</span>
            </div>
            {introGuide ? (
              <ul className="space-y-2 text-xs text-slate-300 list-disc list-inside">
                {introGuide.suggestedProjects.map((proj) => (
                  <li key={proj}>{proj}</li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-athar-slate">لا توجد مشاريع مقترحة مسجلة بعد.</p>
            )}
          </div>
        </div>
      </section>

      {/* H. Learning Resources */}
      <section id="learning-resources" className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <BookOpen className="h-5 w-5" />
          <span>مصادر التعلم المرتبطة بالتخصص ({majorResources.length})</span>
        </h2>
        {majorResources.length === 0 ? (
          <p className="rounded-xl border border-slate-800 bg-athar-navy/40 p-4 text-xs text-athar-slate">
            لا توجد مصادر تعلم مرتبطة بمهارات هذا التخصص مسجلة في قاعدة البيانات حاليًا.
          </p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {majorResources.map((res) => (
              <a
                key={res.id}
                href={res.url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-start justify-between gap-3 rounded-xl border border-slate-800 bg-athar-navy/60 p-4 transition hover:border-cyan-400/50"
              >
                <div>
                  <div className="text-sm font-semibold text-white">{res.title_ar}</div>
                  <div className="mt-1 text-xs text-athar-slate">
                    {res.provider} • {res.resource_type} • {res.is_free ? 'مجاني' : 'مدفوع'}
                  </div>
                </div>
                <ExternalLink className="h-4 w-4 shrink-0 text-cyan-300" />
              </a>
            ))}
          </div>
        )}
      </section>

      {/* I. Study-Plan Analysis CTA */}
      <section className="rounded-2xl border border-athar-gold/35 bg-gradient-to-l from-athar-navy/90 to-athar-black p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-bold text-white">هل لديك خطة دراسية بصيغة PDF؟</h2>
          <p className="mt-1 text-xs md:text-sm text-slate-300">
            انتقل إلى مساحة تحليل الخطة الدراسية لرفع ملفك، استخراج المقررات، ومقارنتها بالخطط المرجعية لتخصص {major.name_ar}.
          </p>
        </div>
        <Link
          to={`/study-plan?major=${major.id}`}
          className="inline-flex items-center gap-2 rounded-xl bg-athar-gold px-5 py-3 text-sm font-bold text-athar-black hover:bg-athar-goldSoft"
        >
          <FileUp className="h-4 w-4" />
          <span>الانتقال إلى خدمة تحليل الخطة الدراسية</span>
        </Link>
      </section>

      {/* C. Course Details Dialog */}
      {selectedCourse && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="course-dialog-title"
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm"
        >
          <div className="cyber-glass max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-3xl border border-cyan-400/40 p-6 space-y-4 shadow-2xl">
            <div className="flex items-start justify-between gap-4">
              <div>
                <span className="font-mono text-xs font-bold text-athar-gold">
                  {selectedCourse.course.code}
                </span>
                <h3 id="course-dialog-title" className="mt-1 text-xl font-bold text-white">
                  {selectedCourse.course.title_ar}
                </h3>
                {selectedCourse.course.title_en && (
                  <p className="text-xs text-athar-slate">{selectedCourse.course.title_en}</p>
                )}
              </div>
              <button
                type="button"
                aria-label="إغلاق تفاصيل المقرر"
                onClick={() => setSelectedCourse(null)}
                className="rounded-xl border border-slate-700 p-2 text-slate-300 hover:border-cyan-400 hover:text-white"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
              <div className="rounded-xl border border-slate-800 bg-athar-black/60 p-3">
                <div className="text-athar-slate">الساعات المعتمدة</div>
                <div className="mt-1 font-bold text-white">{selectedCourse.course.credit_hours}</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/60 p-3">
                <div className="text-athar-slate">النظري / العملي</div>
                <div className="mt-1 font-bold text-cyan-300">
                  {selectedCourse.course.theory_hours} / {selectedCourse.course.practical_hours}
                </div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/60 p-3">
                <div className="text-athar-slate">المستوى / الفصل</div>
                <div className="mt-1 font-bold text-white">
                  {selectedCourse.recommendedSemester
                    ? `فصل ${selectedCourse.recommendedSemester}`
                    : selectedCourse.course.level
                      ? `مستوى ${selectedCourse.course.level}`
                      : 'غير محدد'}
                </div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/60 p-3">
                <div className="text-athar-slate">نوع المتطلب</div>
                <div className="mt-1 font-bold text-athar-gold">
                  {selectedCourse.requirementType
                    ? (REQ_TYPE_LABEL[selectedCourse.requirementType] ?? selectedCourse.requirementType)
                    : 'غير محدد'}
                </div>
              </div>
            </div>

            {selectedCourse.course.description_ar && (
              <div className="space-y-1">
                <h4 className="text-xs font-bold text-cyan-300">وصف المقرر</h4>
                <p className="text-sm leading-relaxed text-slate-200">
                  {selectedCourse.course.description_ar}
                </p>
              </div>
            )}

            <div className="space-y-2">
              <h4 className="text-xs font-bold text-athar-goldSoft">
                مخرجات التعلم ({selectedCourse.course.learning_outcomes?.length ?? 0})
              </h4>
              {!selectedCourse.course.learning_outcomes ||
              selectedCourse.course.learning_outcomes.length === 0 ? (
                <p className="text-xs text-athar-slate">لا توجد مخرجات تعلم مسجلة لهذا المقرر بعد.</p>
              ) : (
                <ul className="space-y-2 text-xs">
                  {selectedCourse.course.learning_outcomes.map((lo) => (
                    <li key={lo.id} className="rounded-xl border border-slate-800 bg-athar-black/50 p-3 space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono text-cyan-300">{lo.code}</span>
                        <span className="text-[11px] text-athar-slate">
                          {BLOOM_LABEL[lo.bloom_level] ?? lo.bloom_level} • {lo.outcome_domain}
                        </span>
                      </div>
                      <p className="text-slate-200">{lo.description_ar}</p>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
