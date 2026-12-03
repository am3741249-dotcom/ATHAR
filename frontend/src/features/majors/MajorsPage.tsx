import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  Cpu,
  GraduationCap,
  Lock,
  Search,
  Shield,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  fetchCareerPaths,
  fetchMajors,
  fetchPublishedReferencePlans,
  ReferencePlanSummary,
  resolveMajorTheme,
} from '../../shared/api/catalog';
import { CyberBackdrop, CyberShieldGraphic } from '../../shared/components/CyberVisuals';
import { MajorIcon } from '../../shared/components/MajorIcon';
import { CYBER_PATH_GUIDES, matchCyberCareerPath } from './CybersecurityMajorPage';
import { getMajorCategoryKey, MajorCategoryFilter } from './majorGuides';

type CurriculumFilter = 'all' | 'with-plan' | 'guide-only';

const CATEGORY_TABS: Array<{ key: MajorCategoryFilter; label: string }> = [
  { key: 'all', label: 'الكل' },
  { key: 'computing', label: 'الحوسبة والتقنية' },
  { key: 'ai', label: 'الذكاء الاصطناعي' },
  { key: 'business', label: 'إدارة الأعمال' },
];

export function MajorsPage() {
  const [searchTerm, setSearchTerm] = useState('');
  const [categoryFilter, setCategoryFilter] = useState<MajorCategoryFilter>('all');
  const [curriculumFilter, setCurriculumFilter] = useState<CurriculumFilter>('all');

  const majorsQuery = useQuery({
    queryKey: ['majors'],
    queryFn: fetchMajors,
    retry: false,
  });

  const referencePlansQuery = useQuery({
    queryKey: ['published-ref-plans'],
    queryFn: fetchPublishedReferencePlans,
    retry: false,
  });

  const careerPathsQuery = useQuery({
    queryKey: ['career-paths'],
    queryFn: fetchCareerPaths,
    retry: false,
  });

  const majors = majorsQuery.data ?? [];
  const referencePlans = referencePlansQuery.data ?? [];
  const careerPaths = careerPathsQuery.data ?? [];

  const plansByMajorId = useMemo(() => {
    const map = new Map<string, ReferencePlanSummary[]>();
    for (const rp of referencePlans) {
      const list = map.get(rp.major_id) ?? [];
      list.push(rp);
      map.set(rp.major_id, list);
    }
    return map;
  }, [referencePlans]);

  const filteredMajors = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    return majors.filter((m) => {
      if (q) {
        const text = `${m.name_ar} ${m.name_en} ${m.slug} ${m.description_ar}`.toLowerCase();
        if (!text.includes(q)) return false;
      }
      if (categoryFilter !== 'all') {
        const cat = getMajorCategoryKey(m.slug, m.name_en, m.name_ar);
        if (cat !== categoryFilter) return false;
      }
      if (curriculumFilter !== 'all') {
        const hasPlans = (plansByMajorId.get(m.id)?.length ?? 0) > 0;
        if (curriculumFilter === 'with-plan' && !hasPlans) return false;
        if (curriculumFilter === 'guide-only' && hasPlans) return false;
      }
      return true;
    });
  }, [majors, searchTerm, categoryFilter, curriculumFilter, plansByMajorId]);

  const cyberMajor = majors.find(
    (m) => resolveMajorTheme(m.slug, m.name_en, m.name_ar).iconKey === 'cyber',
  );

  const hasActiveFilter =
    searchTerm.trim() !== '' || categoryFilter !== 'all' || curriculumFilter !== 'all';

  return (
    <div className="space-y-10">
      {/* Page Hero */}
      <section className="relative overflow-hidden rounded-3xl border border-athar-gold/30 bg-gradient-to-bl from-athar-navy/90 via-athar-deep to-athar-black p-6 md:p-10 shadow-2xl">
        <CyberBackdrop variant="auth" />
        <div className="relative z-10 flex flex-wrap items-center justify-between gap-6">
          <div className="max-w-2xl space-y-3">
            <span className="inline-flex items-center gap-2 rounded-full border border-athar-gold/35 bg-athar-gold/10 px-3 py-1 text-xs font-medium text-athar-goldSoft">
              <GraduationCap className="h-3.5 w-3.5" />
              دليل التخصصات الأكاديمية والمسارات التخصصية
            </span>
            <h1 className="text-2xl md:text-4xl font-bold text-white leading-snug">
              التخصصات المعتمدة وجناح <span className="text-cyan-300">الأمن السيبراني</span>
            </h1>
            <p className="text-sm md:text-base text-slate-300 leading-relaxed">
              تصفح التخصصات المتاحة فعليًا في قاعدة بيانات المنصة مع بيان واضح لتوفر الخطط المرجعية،
              واستكشف بوابة مسارات الأمن السيبراني السبعة بشكل مستقل.
            </p>
          </div>

          <Link
            to="/study-plan"
            className="inline-flex items-center gap-2 rounded-xl bg-athar-gold px-5 py-3 text-sm font-bold text-athar-black shadow-lg transition hover:bg-athar-goldSoft"
          >
            <span>حلل خطتك الدراسية</span>
            <ArrowLeft className="h-4 w-4" />
          </Link>
        </div>
      </section>

      {/* Section 1: Live Academic Majors Directory with Search & Filtering */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-xl font-bold text-athar-gold">
            <Cpu className="h-5 w-5" />
            <span>التخصصات الأكاديمية المتاحة في النظام</span>
          </h2>
          {!majorsQuery.isLoading && !majorsQuery.isError && (
            <span className="rounded-full border border-slate-700 bg-athar-navy/70 px-3 py-1 text-xs text-slate-300">
              المعروض: {filteredMajors.length} من {majors.length}
            </span>
          )}
        </div>

        {/* Search & Filters Toolbar */}
        {!majorsQuery.isLoading && majors.length > 0 && (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/60 p-4 space-y-3">
            <div className="grid gap-3 md:grid-cols-12 items-center">
              <div className="relative md:col-span-6">
                <Search className="pointer-events-none absolute start-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-cyan-300/75" />
                <input
                  type="search"
                  aria-label="ابحث في التخصصات"
                  value={searchTerm}
                  onChange={(e) => setSearchTerm(e.target.value)}
                  placeholder="ابحث باسم التخصص بالعربية أو الإنجليزية..."
                  className="w-full rounded-xl border border-slate-700/80 bg-athar-black/80 py-2 pe-3 ps-10 text-xs sm:text-sm text-white placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
                />
              </div>

              <div className="flex flex-wrap gap-1.5 md:col-span-4">
                {CATEGORY_TABS.map((tab) => (
                  <button
                    key={tab.key}
                    type="button"
                    aria-pressed={categoryFilter === tab.key}
                    onClick={() => setCategoryFilter(tab.key)}
                    className={`rounded-lg px-3 py-1.5 text-xs font-medium transition ${
                      categoryFilter === tab.key
                        ? 'bg-athar-gold text-athar-black font-bold'
                        : 'border border-slate-700 bg-athar-black/50 text-slate-300 hover:border-cyan-400/50'
                    }`}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>

              <div className="md:col-span-2">
                <select
                  aria-label="تصفية حسب توفر الخطة"
                  value={curriculumFilter}
                  onChange={(e) => setCurriculumFilter(e.target.value as CurriculumFilter)}
                  className="w-full rounded-xl border border-slate-700 bg-athar-black/80 px-2.5 py-2 text-xs text-white focus:border-cyan-400 focus:outline-none"
                >
                  <option value="all">جميع الحالات</option>
                  <option value="with-plan">بخطة مرجعية منشورة</option>
                  <option value="guide-only">دليل تعريفي فقط</option>
                </select>
              </div>
            </div>
          </div>
        )}

        {majorsQuery.isLoading && (
          <div className="grid gap-4 md:grid-cols-2">
            {[1, 2, 3, 4].map((i) => (
              <div
                key={i}
                className="h-48 animate-pulse rounded-2xl border border-slate-800 bg-athar-navy/50 p-6"
              />
            ))}
          </div>
        )}

        {majorsQuery.isError && (
          <div className="flex items-start gap-3 rounded-2xl border border-amber-500/40 bg-amber-950/30 p-5 text-sm text-amber-200">
            <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400 mt-0.5" />
            <div>
              <p className="font-semibold">تعذر جلب قائمة التخصصات من الخادم الخلفي حاليًا.</p>
              <p className="mt-1 text-xs text-amber-200/80">
                تأكد من تشغيل الخادم الخلفي وضبط متغير الاتصال، ثم أعد المحاولة.
              </p>
            </div>
          </div>
        )}

        {!majorsQuery.isLoading && !majorsQuery.isError && majors.length === 0 && (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/50 p-6 text-sm text-athar-slate space-y-2">
            <p className="font-semibold text-white">لا توجد تخصصات مفعلة في قاعدة البيانات حاليًا.</p>
            <p className="text-xs">
              يمكن للمدير تهيئة التخصصات الأربعة أو إضافة خطط رسمية عبر لوحة الإدارة أو أداة CLI المدعومة.
            </p>
          </div>
        )}

        {!majorsQuery.isLoading && majors.length > 0 && filteredMajors.length === 0 && (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/50 p-6 flex flex-wrap items-center justify-between gap-4">
            <p className="text-sm text-slate-300">
              لا توجد تخصصات مطابقة لمعايير البحث أو التصفية الحالية.
            </p>
            {hasActiveFilter && (
              <button
                type="button"
                onClick={() => {
                  setSearchTerm('');
                  setCategoryFilter('all');
                  setCurriculumFilter('all');
                }}
                className="rounded-xl border border-cyan-400/50 bg-cyan-500/10 px-4 py-2 text-xs font-semibold text-cyan-200 hover:bg-cyan-500/20"
              >
                إعادة ضبط البحث والفلاتر
              </button>
            )}
          </div>
        )}

        {!majorsQuery.isLoading && filteredMajors.length > 0 && (
          <div className="grid gap-5 md:grid-cols-2">
            {filteredMajors.map((major) => {
              const theme = resolveMajorTheme(major.slug, major.name_en, major.name_ar);
              const majorPlans = plansByMajorId.get(major.id) ?? [];
              const hasCurriculum = majorPlans.length > 0;
              const allDemoPlans = hasCurriculum && majorPlans.every((p) => p.is_demo);

              return (
                <Link
                  key={major.id}
                  to={`/majors/${major.slug}`}
                  className={`group relative flex flex-col justify-between overflow-hidden rounded-2xl border bg-gradient-to-b ${theme.heroGradientClass} ${theme.borderClass} ${theme.glowClass} p-6 transition hover:-translate-y-0.5`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-center gap-3">
                        <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border ${theme.badgeClass}`}>
                          <MajorIcon iconKey={theme.iconKey} className="h-5 w-5" />
                        </div>
                        <div>
                          <p className={`text-[11px] font-mono uppercase tracking-wider ${theme.accentTextClass}`}>
                            {major.name_en}
                          </p>
                          <h3 className="text-lg font-bold text-white">{major.name_ar}</h3>
                        </div>
                      </div>
                      <span className={`shrink-0 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${theme.badgeClass}`}>
                        {theme.categoryAr}
                      </span>
                    </div>

                    <p className="mt-4 text-sm leading-relaxed text-slate-300">{major.description_ar}</p>
                  </div>

                  <div className="mt-5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/80 pt-3">
                    {hasCurriculum ? (
                      <span
                        className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] ${
                          allDemoPlans
                            ? 'border border-amber-500/40 bg-amber-950/60 text-amber-200'
                            : 'border border-emerald-500/40 bg-emerald-950/60 text-emerald-300'
                        }`}
                      >
                        <CheckCircle2 className="h-3 w-3" />
                        {allDemoPlans
                          ? `خطة مرجعية تجريبية (${majorPlans.length})`
                          : `خطة مرجعية موثقة (${majorPlans.length})`}
                      </span>
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-full border border-slate-700 bg-slate-900/80 px-2.5 py-0.5 text-[11px] text-slate-300">
                        <BookOpen className="h-3 w-3 text-cyan-300" />
                        دليل تعريفي — لا توجد خطة جامعية منشورة بعد
                      </span>
                    )}

                    <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300 group-hover:text-cyan-200">
                      <span>استعراض التخصص</span>
                      <ArrowLeft className="h-3.5 w-3.5" />
                    </span>
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      {/* Section 2: Luxury Cybersecurity Spotlight (Career Portal) */}
      <section className="relative overflow-hidden rounded-3xl border border-cyan-500/35 bg-athar-deep/95 p-6 md:p-10 shadow-[0_0_60px_rgba(6,182,212,0.12)]">
        <CyberBackdrop variant="cyber" />

        <div className="relative z-10 space-y-8">
          <div className="grid items-center gap-8 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-8">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-400/35 bg-cyan-500/10 px-3 py-1 text-xs font-semibold text-cyan-200">
                  <Shield className="h-3.5 w-3.5 text-cyan-300" />
                  بوابة الأمن السيبراني — Cybersecurity Career Portal
                </span>
                {cyberMajor ? (
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-950/70 px-3 py-1 text-xs text-emerald-300">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    متاح في النظام
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-950/60 px-3 py-1 text-xs text-amber-200">
                    <Lock className="h-3.5 w-3.5" />
                    كتخصص مستقل: غير مضاف في قاعدة البيانات الحالية — بوابة مسارات مهنية
                  </span>
                )}
              </div>

              <h2 className="text-2xl md:text-3xl font-bold text-white leading-snug">
                منظومة مسارات <span className="text-cyan-300">الأمن السيبراني</span> والدفاع الرقمي
              </h2>
              <p className="text-sm md:text-base leading-relaxed text-slate-300">
                تستعرض هذه البوابة المستقلة المسارات السبعة للأمن السيبراني بشفافية تامة: تربطك مباشرة بأي مسار متاح فعليًا في بيانات المنصة، وتوضح بصدق المسارات التي لم تُفعّل خططها ومعاييرها بعد.
              </p>

              <div className="flex flex-wrap gap-3 pt-1">
                <Link
                  to={cyberMajor ? `/majors/${cyberMajor.slug}` : '/majors/cybersecurity'}
                  className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-l from-cyan-400 to-blue-400 px-5 py-2.5 text-sm font-bold text-athar-deep shadow-[0_0_24px_rgba(34,211,238,0.3)] transition hover:brightness-110"
                >
                  <span>
                    {cyberMajor ? 'استعراض تخصص الأمن السيبراني' : 'افتح بوابة الأمن السيبراني الكاملة'}
                  </span>
                  <ArrowLeft className="h-4 w-4" />
                </Link>
                <Link
                  to="/career-paths"
                  className="inline-flex items-center gap-2 rounded-xl border border-cyan-400/45 bg-cyan-500/10 px-4 py-2.5 text-xs font-semibold text-cyan-200 transition hover:bg-cyan-500/20"
                >
                  <Sparkles className="h-4 w-4 text-cyan-300" />
                  <span>تصفح المسارات المهنية المتاحة في النظام</span>
                </Link>
              </div>
            </div>

            <div className="flex justify-center lg:col-span-4">
              <CyberShieldGraphic size="lg" label="بنية الدفاع والاختبار السيبراني" />
            </div>
          </div>

          {/* 7 Cybersecurity Track Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {CYBER_PATH_GUIDES.map((track, idx) => {
              const Icon = track.icon;
              const liveMatch = matchCyberCareerPath(track, careerPaths);
              const isAvailable = Boolean(liveMatch);

              return (
                <article
                  key={track.id}
                  className={`cyber-glass relative flex flex-col justify-between rounded-2xl border p-5 transition ${
                    isAvailable
                      ? 'border-cyan-400/45 hover:-translate-y-0.5 hover:border-cyan-300 hover:shadow-[0_0_28px_rgba(34,211,238,0.18)]'
                      : 'border-slate-800/90 hover:border-blue-500/35'
                  }`}
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div
                        className={`flex h-10 w-10 items-center justify-center rounded-xl border ${
                          isAvailable
                            ? 'border-cyan-400/45 bg-cyan-500/15 text-cyan-300'
                            : 'border-slate-700 bg-athar-navy/80 text-blue-300'
                        }`}
                      >
                        <Icon className="h-5 w-5" />
                      </div>
                      <span className="font-mono text-[11px] text-cyan-400/60">0{idx + 1}</span>
                    </div>

                    <div className="mt-4 space-y-1">
                      <p className="font-mono text-[11px] uppercase tracking-wider text-cyan-300/80">
                        {track.title_en}
                      </p>
                      <h3 className="text-base font-bold text-white">{track.title_ar}</h3>
                    </div>

                    <p className="mt-2 text-xs leading-relaxed text-slate-300">{track.overview_ar}</p>
                  </div>

                  <div className="mt-5 border-t border-slate-800/80 pt-3">
                    {liveMatch ? (
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1 rounded-full border border-emerald-500/40 bg-emerald-950/70 px-2.5 py-0.5 text-[11px] text-emerald-300">
                          <ShieldCheck className="h-3 w-3" />
                          متاح في النظام
                        </span>
                        <Link
                          to={`/career-paths/${liveMatch.slug}`}
                          className="inline-flex items-center gap-1 text-xs font-semibold text-cyan-300 hover:text-cyan-200"
                        >
                          <span>استعراض المسار</span>
                          <ArrowLeft className="h-3.5 w-3.5" />
                        </Link>
                      </div>
                    ) : (
                      <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-900/80 px-2.5 py-0.5 text-[11px] text-slate-400">
                        <Lock className="h-3 w-3 text-slate-500" />
                        غير متاح في بيانات النظام حاليًا
                      </span>
                    )}
                  </div>
                </article>
              );
            })}
          </div>
        </div>
      </section>
    </div>
  );
}
