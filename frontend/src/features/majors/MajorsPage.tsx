import { useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  ArrowLeft,
  Cpu,
  GraduationCap,
  Lock,
  Shield,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  fetchCareerPaths,
  fetchMajors,
  resolveMajorTheme,
} from '../../shared/api/catalog';
import { CyberBackdrop, CyberShieldGraphic } from '../../shared/components/CyberVisuals';
import { MajorIcon } from '../../shared/components/MajorIcon';
import { CYBER_PATH_GUIDES, matchCyberCareerPath } from './CybersecurityMajorPage';

export function MajorsPage() {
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

  const majors = majorsQuery.data ?? [];
  const careerPaths = careerPathsQuery.data ?? [];
  const cyberMajor = majors.find(
    (m) => resolveMajorTheme(m.slug, m.name_en, m.name_ar).iconKey === 'cyber',
  );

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
              تصفح التخصصات المتاحة فعليًا في قاعدة بيانات المنصة مع الخطط المرجعية الموثقة، واستكشف
              خارطة مسارات الأمن السيبراني السبعة وحالتها الفعلية في النظام.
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

      {/* Section 1: Live Majors from Backend */}
      <section className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="flex items-center gap-2 text-xl font-bold text-athar-gold">
            <Cpu className="h-5 w-5" />
            <span>التخصصات المتاحة في النظام</span>
          </h2>
          {!majorsQuery.isLoading && !majorsQuery.isError && (
            <span className="rounded-full border border-slate-700 bg-athar-navy/70 px-3 py-1 text-xs text-slate-300">
              إجمالي التخصصات المتاحة: {majors.length}
            </span>
          )}
        </div>

        {majorsQuery.isLoading && (
          <div className="grid gap-4 md:grid-cols-2">
            {[1, 2].map((i) => (
              <div
                key={i}
                className="h-44 animate-pulse rounded-2xl border border-slate-800 bg-athar-navy/50 p-6"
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
                يمكنك المحاولة لاحقًا أو فتح مسار{' '}
                <Link to="/majors/information-technology" className="underline text-athar-gold">
                  تقنية المعلومات
                </Link>{' '}
                مباشرة عند اتصال الخادم.
              </p>
            </div>
          </div>
        )}

        {!majorsQuery.isLoading && !majorsQuery.isError && majors.length === 0 && (
          <div className="rounded-2xl border border-slate-800 bg-athar-navy/50 p-6 text-sm text-athar-slate">
            لا توجد تخصصات مفعلة في قاعدة البيانات حاليًا. يمكن للمدير إضافة التخصصات والخطط المرجعية عبر لوحة الإدارة.
          </div>
        )}

        {!majorsQuery.isLoading && majors.length > 0 && (
          <div className="grid gap-5 md:grid-cols-2">
            {majors.map((major) => {
              const theme = resolveMajorTheme(major.slug, major.name_en, major.name_ar);
              return (
                <Link
                  key={major.id}
                  to={`/majors/${major.slug}`}
                  className={`group relative overflow-hidden rounded-2xl border bg-gradient-to-b ${theme.heroGradientClass} ${theme.borderClass} ${theme.glowClass} p-6 transition hover:-translate-y-0.5`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <div className={`flex h-11 w-11 items-center justify-center rounded-xl border ${theme.badgeClass}`}>
                        <MajorIcon iconKey={theme.iconKey} className="h-5 w-5" />
                      </div>
                      <div>
                        <p className={`text-[11px] font-mono uppercase tracking-wider ${theme.accentTextClass}`}>
                          {major.name_en}
                        </p>
                        <h3 className="text-lg font-bold text-white">{major.name_ar}</h3>
                      </div>
                    </div>
                    <span
                      className={`shrink-0 rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                        major.is_demo
                          ? 'border border-amber-500/40 bg-amber-950/60 text-amber-200'
                          : 'border border-emerald-500/40 bg-emerald-950/60 text-emerald-300'
                      }`}
                    >
                      {major.is_demo ? 'بيانات تجريبية للعرض' : 'متاح في النظام'}
                    </span>
                  </div>

                  <p className="mt-4 text-sm leading-relaxed text-slate-300">{major.description_ar}</p>

                  <div className="mt-5 inline-flex items-center gap-1.5 text-xs font-semibold text-cyan-300 group-hover:text-cyan-200">
                    <span>استعراض الخطة والمسارات</span>
                    <ArrowLeft className="h-3.5 w-3.5" />
                  </div>
                </Link>
              );
            })}
          </div>
        )}
      </section>

      {/* Section 2: Luxury Cybersecurity Spotlight */}
      <section className="relative overflow-hidden rounded-3xl border border-cyan-500/35 bg-athar-deep/95 p-6 md:p-10 shadow-[0_0_60px_rgba(6,182,212,0.12)]">
        <CyberBackdrop variant="cyber" />

        <div className="relative z-10 space-y-8">
          <div className="grid items-center gap-8 lg:grid-cols-12">
            <div className="space-y-4 lg:col-span-8">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-cyan-400/35 bg-cyan-500/10 px-3 py-1 text-xs font-semibold text-cyan-200">
                  <Shield className="h-3.5 w-3.5 text-cyan-300" />
                  تخصص الأمن السيبراني — Cybersecurity
                </span>
                {cyberMajor ? (
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-950/70 px-3 py-1 text-xs text-emerald-300">
                    <ShieldCheck className="h-3.5 w-3.5" />
                    متاح في النظام
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-950/60 px-3 py-1 text-xs text-amber-200">
                    <Lock className="h-3.5 w-3.5" />
                    كتخصص مستقل: غير مضاف في قاعدة البيانات الحالية — قريبًا
                  </span>
                )}
              </div>

              <h2 className="text-2xl md:text-3xl font-bold text-white leading-snug">
                منظومة مسارات <span className="text-cyan-300">الأمن السيبراني</span> والدفاع الرقمي
              </h2>
              <p className="text-sm md:text-base leading-relaxed text-slate-300">
                تستعرض هذه الواجهة التخصصية المجالات السبعة المحورية للأمن السيبراني بشفافية تامة:
                تربطك مباشرة بأي مسار متاح فعليًا في بيانات المنصة، وتوضح بصدق المسارات التي لم
                تُفعّل خططها ومعاييرها بعد.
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
