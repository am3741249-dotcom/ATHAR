import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowLeft,
  Award,
  BookOpen,
  Bot,
  Briefcase,
  Compass,
  ExternalLink,
  FileBarChart2,
  FileUp,
  GraduationCap,
  Shield,
  ShieldCheck,
  Sparkles,
  UserCheck,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  fetchCareerPaths,
  fetchLearningResources,
  fetchMajors,
  fetchMyPlans,
  fetchMyPracticalEvidences,
  fetchMyReports,
  resolveMajorTheme,
} from '../../shared/api/catalog';
import { CyberBackdrop } from '../../shared/components/CyberVisuals';
import { MajorIcon } from '../../shared/components/MajorIcon';
import { useAuth } from '../auth/AuthContext';

export function DashboardPage() {
  const { user } = useAuth();
  const isStudent = user?.role === 'student';

  const majorsQuery = useQuery({
    queryKey: ['majors'],
    queryFn: fetchMajors,
    retry: false,
  });

  const careerPathsQuery = useQuery({
    queryKey: ['career-paths'],
    queryFn: fetchCareerPaths,
    retry: false,
  });

  const resourcesQuery = useQuery({
    queryKey: ['learning-resources'],
    queryFn: () => fetchLearningResources(),
    retry: false,
  });

  const plansQuery = useQuery({
    queryKey: ['my-plans'],
    queryFn: fetchMyPlans,
    enabled: isStudent,
    retry: false,
  });

  const reportsQuery = useQuery({
    queryKey: ['my-reports'],
    queryFn: fetchMyReports,
    enabled: isStudent,
    retry: false,
  });

  const evidencesQuery = useQuery({
    queryKey: ['my-practical-evidences'],
    queryFn: fetchMyPracticalEvidences,
    enabled: isStudent,
    retry: false,
  });

  const majors = majorsQuery.data ?? [];
  const careerPaths = careerPathsQuery.data ?? [];
  const resources = resourcesQuery.data ?? [];
  const plans = plansQuery.data ?? [];
  const reports = reportsQuery.data ?? [];
  const evidences = evidencesQuery.data ?? [];

  const hasCyberMajorInDb = majors.some(
    (m) => resolveMajorTheme(m.slug, m.name_en, m.name_ar).iconKey === 'cyber',
  );

  const verifiedCoursesCount = plans.reduce(
    (acc, p) => acc + p.extracted_courses.filter((c) => c.student_verified).length,
    0,
  );
  const verifiedEvidencesCount = evidences.filter((e) => e.verification_status === 'verified').length;
  const latestComputableReport = reports.find((r) => r.alignment_computable && r.plan_alignment_score !== null);

  return (
    <div className="space-y-10">
      {/* A. Welcome Hero */}
      <section className="relative overflow-hidden rounded-3xl border border-athar-gold/35 bg-gradient-to-bl from-athar-navy/95 via-athar-deep to-athar-black p-6 md:p-10 shadow-[0_0_55px_rgba(212,175,55,0.1)]">
        <CyberBackdrop variant="auth" />
        <div className="relative z-10 flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-3xl space-y-4">
            <span className="inline-flex items-center gap-2 rounded-full border border-athar-gold/40 bg-athar-gold/10 px-3 py-1 text-xs font-semibold text-athar-goldSoft">
              <Sparkles className="h-3.5 w-3.5 text-athar-gold" />
              لوحة الطالب الأكاديمية والمهنية
            </span>
            <h1 className="text-2xl sm:text-3xl md:text-4xl font-bold leading-snug text-white">
              أهلًا بك{user?.full_name ? `، ${user.full_name}` : ''} في <span className="text-athar-gold">أثَر</span>
            </h1>
            <p className="text-sm md:text-base leading-relaxed text-slate-300">
              استكشف التخصصات الأكاديمية المعتمدة، راجع الخطط الدراسية والمقررات حسب المستويات، وتعرّف على المسارات المهنية والمهارات المطلوبة، ثم قارن خطتك الدراسية متى أردت عبر خدمة التحليل المستقلة.
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <Link
                to="/majors"
                className="inline-flex items-center gap-2 rounded-xl bg-athar-gold px-5 py-2.5 text-sm font-bold text-athar-black shadow-lg transition hover:bg-athar-goldSoft"
              >
                <GraduationCap className="h-4 w-4" />
                <span>استكشاف التخصصات</span>
              </Link>
              <Link
                to="/majors/cybersecurity"
                className="inline-flex items-center gap-2 rounded-xl border border-cyan-400/50 bg-cyan-500/10 px-4 py-2.5 text-sm font-semibold text-cyan-200 transition hover:bg-cyan-500/20"
              >
                <Shield className="h-4 w-4 text-cyan-300" />
                <span>بوابة الأمن السيبراني</span>
              </Link>
              <Link
                to="/study-plan"
                className="inline-flex items-center gap-2 rounded-xl border border-athar-gold/40 bg-athar-navy/70 px-4 py-2.5 text-sm font-semibold text-athar-goldSoft transition hover:bg-athar-gold/10"
              >
                <FileUp className="h-4 w-4" />
                <span>تحليل خطتي الدراسية</span>
              </Link>
              <Link
                to="/ai-assistant"
                className="inline-flex items-center gap-2 rounded-xl border border-cyan-400/50 bg-gradient-to-l from-cyan-500/20 to-blue-500/20 px-4 py-2.5 text-sm font-semibold text-cyan-200 transition hover:border-cyan-300"
              >
                <Bot className="h-4 w-4 text-cyan-300" />
                <span>اسأل أثَر AI</span>
              </Link>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:w-auto lg:min-w-[270px]">
            <div className="rounded-2xl border border-slate-800/90 bg-athar-navy/80 p-4">
              <div className="text-xs text-athar-slate">التخصصات المتاحة</div>
              <div className="mt-1 text-2xl font-bold text-white">
                {majorsQuery.isLoading ? '—' : majors.length}
              </div>
            </div>
            <div className="rounded-2xl border border-slate-800/90 bg-athar-navy/80 p-4">
              <div className="text-xs text-athar-slate">المسارات المهنية</div>
              <div className="mt-1 text-2xl font-bold text-cyan-300">
                {careerPathsQuery.isLoading ? '—' : careerPaths.length}
              </div>
            </div>
            <div className="rounded-2xl border border-slate-800/90 bg-athar-navy/80 p-4">
              <div className="text-xs text-athar-slate">مصادر التعلم</div>
              <div className="mt-1 text-2xl font-bold text-athar-gold">
                {resourcesQuery.isLoading ? '—' : resources.length}
              </div>
            </div>
            <div className="rounded-2xl border border-slate-800/90 bg-athar-navy/80 p-4">
              <div className="text-xs text-athar-slate">تقاريري المحفوظة</div>
              <div className="mt-1 text-2xl font-bold text-emerald-300">
                {isStudent ? (reportsQuery.isLoading ? '—' : reports.length) : '—'}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* B. Academic Majors Section */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="flex items-center gap-2 text-xl font-bold text-athar-gold">
              <GraduationCap className="h-5 w-5" />
              <span>التخصصات الأكاديمية</span>
            </h2>
            <p className="mt-1 text-xs text-athar-slate">
              اختر تخصصًا لفتح صفحته المستقلة واستعراض خطته الدراسية ومقرراته ومساراته.
            </p>
          </div>
          <Link
            to="/majors"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300 hover:text-cyan-200"
          >
            <span>عرض دليل التخصصات الكامل</span>
            <ArrowLeft className="h-3.5 w-3.5" />
          </Link>
        </div>

        {majorsQuery.isLoading && (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((idx) => (
              <div
                key={idx}
                className="h-48 animate-pulse rounded-2xl border border-slate-800 bg-athar-navy/50 p-6"
              />
            ))}
          </div>
        )}

        {majorsQuery.isError && (
          <div className="flex items-start gap-3 rounded-2xl border border-amber-500/40 bg-amber-950/30 p-5 text-sm text-amber-200">
            <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400 mt-0.5" />
            <div>
              تعذر تحميل التخصصات من الخادم حاليًا. تحقق من اتصال واجهة برمجة التطبيقات.
            </div>
          </div>
        )}

        {!majorsQuery.isLoading && !majorsQuery.isError && majors.length === 0 && (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/60 p-6 space-y-3">
            <h3 className="text-base font-bold text-white">لا توجد تخصصات منشورة في قاعدة البيانات بعد</h3>
            <p className="text-sm text-slate-300 leading-relaxed">
              لا تعرض المنصة تخصصات وهمية. لإضافة التخصصات والخطط المرجعية، يمكن للمدير استخدام لوحة الإدارة أو تشغيل أداة تهيئة البيانات المرجعية المدعومة في النظام.
            </p>
            {user?.role === 'admin' && (
              <Link
                to="/admin"
                className="inline-flex items-center gap-1.5 rounded-xl bg-athar-gold px-4 py-2 text-xs font-bold text-athar-black"
              >
                فتح لوحة الإدارة لإضافة التخصصات
              </Link>
            )}
          </div>
        )}

        {!majorsQuery.isLoading && (
          <div className="grid gap-5 md:grid-cols-2 lg:grid-cols-3">
            {majors.map((major) => {
              const theme = resolveMajorTheme(major.slug, major.name_en, major.name_ar);
              return (
                <Link
                  key={major.id}
                  to={`/majors/${major.slug}`}
                  className={`group flex flex-col justify-between rounded-2xl border bg-gradient-to-b ${theme.heroGradientClass} ${theme.borderClass} ${theme.glowClass} p-6 transition hover:-translate-y-0.5`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div className={`flex h-11 w-11 items-center justify-center rounded-xl border ${theme.badgeClass}`}>
                        <MajorIcon iconKey={theme.iconKey} className="h-5 w-5" />
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] ${
                          major.is_demo
                            ? 'border border-amber-500/40 bg-amber-950/60 text-amber-200'
                            : 'border border-emerald-500/40 bg-emerald-950/60 text-emerald-300'
                        }`}
                      >
                        {major.is_demo ? 'بيانات تجريبية' : 'معتمد في النظام'}
                      </span>
                    </div>

                    <p className={`mt-4 text-[11px] font-medium ${theme.accentTextClass}`}>
                      {theme.categoryAr}
                    </p>
                    <h3 className="mt-1 text-lg font-bold text-white">{major.name_ar}</h3>
                    <p className="text-[11px] font-mono text-athar-slate">{major.name_en}</p>
                    <p className="mt-3 text-xs leading-relaxed text-slate-300 line-clamp-3">
                      {major.description_ar}
                    </p>
                  </div>

                  <div className="mt-5 flex items-center justify-between border-t border-slate-800/80 pt-3 text-xs font-semibold text-cyan-300 group-hover:text-cyan-200">
                    <span>استكشاف التخصص</span>
                    <ArrowLeft className="h-4 w-4" />
                  </div>
                </Link>
              );
            })}

            {/* Featured Cybersecurity Portal Card when not already returned as a DB major */}
            {!hasCyberMajorInDb && (
              <Link
                to="/majors/cybersecurity"
                className="group relative flex flex-col justify-between overflow-hidden rounded-2xl border border-cyan-400/45 bg-gradient-to-b from-athar-navy/95 via-athar-deep to-athar-black p-6 shadow-[0_0_40px_rgba(6,182,212,0.14)] transition hover:-translate-y-0.5 hover:border-cyan-300"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex h-11 w-11 items-center justify-center rounded-xl border border-cyan-400/40 bg-cyan-500/15 text-cyan-300">
                      <Shield className="h-5 w-5" />
                    </div>
                    <span className="rounded-full border border-cyan-400/35 bg-cyan-500/10 px-2.5 py-0.5 text-[11px] text-cyan-200">
                      بوابة تخصصية مميزة
                    </span>
                  </div>
                  <p className="mt-4 text-[11px] font-medium text-cyan-300">
                    الأمن السيبراني والدفاع الرقمي
                  </p>
                  <h3 className="mt-1 text-lg font-bold text-white">تخصص الأمن السيبراني</h3>
                  <p className="text-[11px] font-mono text-athar-slate">Cybersecurity</p>
                  <p className="mt-3 text-xs leading-relaxed text-slate-300">
                    استكشف المسارات السبعة للأمن السيبراني والمهارات المرتبطة بها في النظام مع تمييز واضح بين البيانات الفعلية والدليل التعريفي.
                  </p>
                </div>

                <div className="mt-5 flex items-center justify-between border-t border-slate-800/80 pt-3 text-xs font-semibold text-cyan-300 group-hover:text-cyan-200">
                  <span>فتح بوابة الأمن السيبراني</span>
                  <ArrowLeft className="h-4 w-4" />
                </div>
              </Link>
            )}
          </div>
        )}
      </section>

      {/* C. Career Exploration Section */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-xl font-bold text-athar-gold">
            <Briefcase className="h-5 w-5" />
            <span>استكشاف المسارات المهنية</span>
          </h2>
          <Link
            to="/career-paths"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300 hover:text-cyan-200"
          >
            <span>جميع المسارات ({careerPaths.length})</span>
            <ArrowLeft className="h-3.5 w-3.5" />
          </Link>
        </div>

        {careerPathsQuery.isLoading ? (
          <div className="grid gap-4 md:grid-cols-2">
            {[1, 2].map((idx) => (
              <div key={idx} className="h-32 animate-pulse rounded-2xl border border-slate-800 bg-athar-navy/50" />
            ))}
          </div>
        ) : careerPaths.length === 0 ? (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/50 p-5 text-sm text-athar-slate">
            لا توجد مسارات مهنية مفعّلة في قاعدة البيانات حاليًا.
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {careerPaths.slice(0, 4).map((cp) => (
              <Link
                key={cp.id}
                to={`/career-paths/${cp.slug}`}
                className="group rounded-2xl border border-slate-800 bg-athar-navy/70 p-5 transition hover:border-cyan-400/50"
              >
                <div className="flex items-center justify-between gap-2">
                  <h3 className="font-bold text-white group-hover:text-cyan-200">{cp.title_ar}</h3>
                  <Award className="h-4 w-4 shrink-0 text-athar-gold" />
                </div>
                <p className="mt-0.5 text-xs font-mono text-athar-goldSoft">{cp.title_en}</p>
                <p className="mt-2 text-xs leading-relaxed text-slate-300">{cp.description_ar}</p>
              </Link>
            ))}
          </div>
        )}
      </section>

      {/* D. Student Services Section */}
      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-xl font-bold text-athar-gold">
          <Compass className="h-5 w-5" />
          <span>خدمات الطالب والمنصة</span>
        </h2>

        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
          <Link
            to="/study-plan"
            className="rounded-2xl border border-athar-gold/30 bg-athar-navy/75 p-4 transition hover:border-athar-gold"
          >
            <FileUp className="h-5 w-5 text-athar-gold" />
            <h3 className="mt-3 text-sm font-bold text-white">تحليل خطتي الدراسية</h3>
            <p className="mt-1 text-xs text-slate-300">رفع خطتك PDF ومقارنتها بالخطة المرجعية.</p>
          </Link>

          <Link
            to="/majors"
            className="rounded-2xl border border-cyan-500/25 bg-athar-navy/75 p-4 transition hover:border-cyan-400"
          >
            <BookOpen className="h-5 w-5 text-cyan-300" />
            <h3 className="mt-3 text-sm font-bold text-white">المقررات والتخصصات</h3>
            <p className="mt-1 text-xs text-slate-300">تصفح الخطط حسب المستويات والفصول والمقررات.</p>
          </Link>

          <Link
            to="/career-paths"
            className="rounded-2xl border border-blue-500/25 bg-athar-navy/75 p-4 transition hover:border-blue-400"
          >
            <Briefcase className="h-5 w-5 text-blue-300" />
            <h3 className="mt-3 text-sm font-bold text-white">المسارات المهنية</h3>
            <p className="mt-1 text-xs text-slate-300">المهارات المطلوبة ومعايير الإتقان العملي.</p>
          </Link>

          <a
            href="#dashboard-resources"
            className="rounded-2xl border border-emerald-500/25 bg-athar-navy/75 p-4 transition hover:border-emerald-400"
          >
            <ShieldCheck className="h-5 w-5 text-emerald-300" />
            <h3 className="mt-3 text-sm font-bold text-white">مصادر التعلم</h3>
            <p className="mt-1 text-xs text-slate-300">مراجع ومختبرات ومشاريع مرتبطة بالمهارات.</p>
          </a>

          <Link
            to="/profile"
            className="rounded-2xl border border-slate-700 bg-athar-navy/75 p-4 transition hover:border-athar-gold/60"
          >
            <UserCheck className="h-5 w-5 text-athar-goldSoft" />
            <h3 className="mt-3 text-sm font-bold text-white">حسابي</h3>
            <p className="mt-1 text-xs text-slate-300">الملف الأكاديمي، التقارير، وإدارة الجلسة.</p>
          </Link>

          <Link
            to="/ai-assistant"
            className="rounded-2xl border border-cyan-400/40 bg-gradient-to-b from-cyan-950/35 to-athar-navy/80 p-4 transition hover:border-cyan-300"
          >
            <Bot className="h-5 w-5 text-cyan-300" />
            <h3 className="mt-3 text-sm font-bold text-white">اسأل أثَر AI</h3>
            <p className="mt-1 text-xs text-slate-300">مستشارك الأكاديمي والمهني المخصص.</p>
          </Link>
        </div>
      </section>

      {/* E. Academic Progress (Only verified real student data) */}
      {isStudent && (
        <section className="rounded-2xl border border-slate-800 bg-athar-navy/70 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
              <FileBarChart2 className="h-5 w-5" />
              <span>التقدم الأكاديمي الموثق</span>
            </h2>
            <Link to="/reports" className="text-xs font-semibold text-cyan-300 hover:underline">
              عرض كل التقارير ({reports.length})
            </Link>
          </div>

          {plans.length === 0 && reports.length === 0 ? (
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800 bg-athar-black/50 p-4">
              <p className="text-xs sm:text-sm text-slate-300">
                لم يتم تسجيل أي خطط مرفوعة أو تقارير تحليل لحسابك حتى الآن. لا تُحتسب أي نسب تقدم إلا بناءً على خطة معتمدة وتقرير موثق.
              </p>
              <Link
                to="/study-plan"
                className="rounded-lg bg-athar-gold px-4 py-2 text-xs font-bold text-athar-black hover:bg-athar-goldSoft"
              >
                ابدأ تحليل خطتك
              </Link>
            </div>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
                <div className="text-xs text-athar-slate">الخطط المرفوعة</div>
                <div className="mt-1 text-xl font-bold text-white">{plans.length}</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
                <div className="text-xs text-athar-slate">المقررات المعتمدة</div>
                <div className="mt-1 text-xl font-bold text-cyan-300">{verifiedCoursesCount}</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
                <div className="text-xs text-athar-slate">الأدلة العملية المعتمدة</div>
                <div className="mt-1 text-xl font-bold text-emerald-300">{verifiedEvidencesCount}</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
                <div className="text-xs text-athar-slate">أحدث نسبة توافق خطة</div>
                <div className="mt-1 text-xl font-bold text-athar-gold">
                  {latestComputableReport ? `${latestComputableReport.plan_alignment_score}%` : 'غير محسوبة بعد'}
                </div>
              </div>
            </div>
          )}
        </section>
      )}

      {/* Live Learning Resources Preview */}
      <section id="dashboard-resources" className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <BookOpen className="h-5 w-5" />
          <span>مصادر التعلم الموثقة ({resources.length})</span>
        </h2>

        {resources.length === 0 ? (
          <p className="rounded-xl border border-slate-800 bg-athar-navy/40 p-4 text-xs text-athar-slate">
            لا توجد مصادر تعلم مسجلة في قاعدة البيانات حاليًا.
          </p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {resources.slice(0, 6).map((res) => (
              <a
                key={res.id}
                href={res.url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-start justify-between gap-3 rounded-xl border border-slate-800 bg-athar-navy/60 p-4 transition hover:border-cyan-400/50"
              >
                <div className="space-y-1">
                  <div className="text-sm font-semibold text-white">{res.title_ar}</div>
                  <div className="text-xs text-athar-slate">
                    {res.provider} • {res.resource_type} • {res.is_free ? 'مجاني' : 'مدفوع'}
                  </div>
                </div>
                <ExternalLink className="h-4 w-4 shrink-0 text-cyan-300" />
              </a>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
