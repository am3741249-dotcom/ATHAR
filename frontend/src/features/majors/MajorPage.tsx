import { useQuery } from '@tanstack/react-query';
import { BookOpen, Briefcase, CheckCircle2, FileCheck2, AlertTriangle } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { apiFetch } from '../../shared/api/client';

interface MajorDetailResponse {
  major: {
    id: string;
    slug: string;
    name_ar: string;
    name_en: string;
    description_ar: string;
    is_demo: boolean;
  };
  reference_plans: Array<{
    id: string;
    title_ar: string;
    university_name_display: string;
    version: string;
    total_credits: number;
    mandatory_credits_required: number;
    elective_credits_required: number;
    source_title: string;
    source_url: string | null;
    source_document_ref: string | null;
    academic_year: string;
    collected_at: string;
    verification_status: string;
    is_demo: boolean;
  }>;
  career_paths: Array<{
    id: string;
    slug: string;
    title_ar: string;
    title_en: string;
    description_ar: string;
    is_demo: boolean;
  }>;
  featured_courses: Array<{
    id: string;
    code: string;
    title_ar: string;
    title_en: string | null;
    credit_hours: string;
    theory_hours: string;
    practical_hours: string;
    level: number | null;
  }>;
  featured_skills: Array<{
    id: string;
    slug: string;
    name_ar: string;
    name_en: string;
    category: string;
  }>;
}

export function MajorPage() {
  const { slug = 'information-technology' } = useParams<{ slug: string }>();

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['major', slug],
    queryFn: () => apiFetch<MajorDetailResponse>(`/majors/${slug}`),
  });

  if (isLoading) {
    return <div className="py-12 text-center text-athar-slate">جارٍ تحميل بيانات التخصص...</div>;
  }

  if (isError || !data) {
    return (
      <div className="rounded-xl border border-amber-500/40 bg-amber-950/30 p-6 text-amber-200">
        {error instanceof Error ? error.message : 'تعذر تحميل التخصص.'}
      </div>
    );
  }

  const { major, reference_plans, career_paths, featured_courses, featured_skills } = data;

  return (
    <div className="space-y-8">
      {major.is_demo && (
        <div className="flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-950/30 p-4 text-sm text-amber-200">
          <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400 mt-0.5" />
          <div>
            <strong>تنبيه موثوقية البيانات:</strong> البيانات المعروضة حاليًا موسومة كـ{' '}
            <span className="underline">بيانات تجريبية للعرض التقني فقط</span> وليست خطة جامعية رسمية معتمدة. يمكن للمدير إضافة الخطط الرسمية الموثقة من لوحة الإدارة.
          </div>
        </div>
      )}

      <section className="rounded-2xl border border-athar-gold/30 bg-athar-navy/80 p-6 md:p-8">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs text-athar-goldSoft uppercase tracking-wider">{major.name_en}</p>
            <h1 className="mt-1 text-2xl md:text-3xl font-bold text-white">{major.name_ar}</h1>
          </div>
          <Link
            to="/plans"
            className="rounded-lg bg-athar-gold px-4 py-2.5 text-sm font-bold text-athar-black hover:bg-athar-goldSoft"
          >
            ارفع خطتك الدراسية للتحليل
          </Link>
        </div>
        <p className="mt-4 text-sm md:text-base text-slate-300 leading-relaxed">{major.description_ar}</p>
      </section>

      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <FileCheck2 className="h-5 w-5" />
          الخطط المرجعية المنشورة والموثقة ({reference_plans.length})
        </h2>
        {reference_plans.length === 0 ? (
          <p className="rounded-xl border border-slate-800 bg-athar-navy/40 p-4 text-sm text-athar-slate">
            لا توجد خطط مرجعية موثقة ومنشورة لهذا التخصص بعد.
          </p>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {reference_plans.map((rp) => (
              <div key={rp.id} className="rounded-xl border border-slate-800 bg-athar-navy/60 p-5 space-y-2">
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
                <div className="pt-2 border-t border-slate-800/80 text-xs text-athar-slate space-y-1">
                  <p>المصدر: {rp.source_title}</p>
                  <p>تاريخ جمع البيانات: {rp.collected_at}</p>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <Briefcase className="h-5 w-5" />
          المسارات المهنية المرتبطة ({career_paths.length})
        </h2>
        <div className="grid gap-4 md:grid-cols-2">
          {career_paths.map((cp) => (
            <Link
              key={cp.id}
              to={`/career-paths/${cp.slug}`}
              className="block rounded-xl border border-slate-800 bg-athar-navy/60 p-5 hover:border-athar-gold/50 transition"
            >
              <h3 className="font-bold text-white">{cp.title_ar}</h3>
              <p className="text-xs text-athar-goldSoft mt-0.5">{cp.title_en}</p>
              <p className="mt-2 text-sm text-slate-300">{cp.description_ar}</p>
            </Link>
          ))}
        </div>
      </section>

      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <BookOpen className="h-5 w-5" />
          المقررات المرجعية ({featured_courses.length})
        </h2>
        <div className="overflow-x-auto rounded-xl border border-slate-800">
          <table className="w-full text-right text-sm">
            <thead className="bg-athar-navy text-athar-goldSoft">
              <tr>
                <th className="p-3">الرمز</th>
                <th className="p-3">اسم المقرر</th>
                <th className="p-3">الساعات المعتمدة</th>
                <th className="p-3">نظري</th>
                <th className="p-3">عملي/معمل</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800 bg-athar-black/40">
              {featured_courses.map((c) => (
                <tr key={c.id}>
                  <td className="p-3 font-mono text-athar-gold">{c.code}</td>
                  <td className="p-3">
                    <div className="font-medium text-white">{c.title_ar}</div>
                    {c.title_en && <div className="text-xs text-athar-slate">{c.title_en}</div>}
                  </td>
                  <td className="p-3">{c.credit_hours}</td>
                  <td className="p-3">{c.theory_hours}</td>
                  <td className="p-3">{c.practical_hours}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-bold text-athar-gold">المهارات المستهدفة ({featured_skills.length})</h2>
        <div className="flex flex-wrap gap-2">
          {featured_skills.map((s) => (
            <span
              key={s.id}
              className="rounded-lg border border-athar-gold/30 bg-athar-navyLight px-3 py-1.5 text-xs text-slate-100"
            >
              {s.name_ar} <span className="text-athar-slate">({s.name_en})</span>
            </span>
          ))}
        </div>
      </section>
    </div>
  );
}
