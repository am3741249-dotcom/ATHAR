import { useQuery } from '@tanstack/react-query';
import { Briefcase, Award, ShieldAlert } from 'lucide-react';
import { Link, useParams } from 'react-router-dom';
import { apiFetch } from '../../shared/api/client';

interface CareerPathSummary {
  id: string;
  slug: string;
  title_ar: string;
  title_en: string;
  description_ar: string;
  is_demo: boolean;
}

interface CareerPathDetail extends CareerPathSummary {
  skills: Array<{
    skill_id: string;
    slug: string;
    name_ar: string;
    name_en: string;
    category: string;
    priority: string;
    requires_practical_mastery: boolean;
    required_rubric_level: string;
  }>;
  rubric_criteria: Array<{
    id: string;
    skill_id: string;
    title_ar: string;
    criterion_description_ar: string;
    minimum_passing_evidence: string;
  }>;
}

export function CareerPathsListPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['career-paths'],
    queryFn: () => apiFetch<CareerPathSummary[]>('/career-paths'),
  });

  if (isLoading) return <div className="py-8 text-center text-athar-slate">جارٍ تحميل المسارات المهنية...</div>;

  return (
    <div className="space-y-6">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-athar-gold">
        <Briefcase className="h-6 w-6" />
        المسارات المهنية
      </h1>
      <div className="grid gap-4 md:grid-cols-2">
        {(data || []).map((cp) => (
          <Link
            key={cp.id}
            to={`/career-paths/${cp.slug}`}
            className="rounded-xl border border-slate-800 bg-athar-navy/70 p-6 hover:border-athar-gold/50 transition"
          >
            <h2 className="text-lg font-bold text-white">{cp.title_ar}</h2>
            <p className="text-xs text-athar-goldSoft">{cp.title_en}</p>
            <p className="mt-2 text-sm text-slate-300">{cp.description_ar}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}

export function CareerPathDetailPage() {
  const { slug = '' } = useParams<{ slug: string }>();
  const { data, isLoading, isError } = useQuery({
    queryKey: ['career-path', slug],
    queryFn: () => apiFetch<CareerPathDetail>(`/career-paths/${slug}`),
  });

  if (isLoading) return <div className="py-8 text-center text-athar-slate">جارٍ تحميل تفاصيل المسار...</div>;
  if (isError || !data) {
    return <div className="rounded-xl border border-red-500/40 p-4 text-red-200">المسار المهني غير موجود.</div>;
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-athar-gold/30 bg-athar-navy/80 p-6">
        <p className="text-xs text-athar-goldSoft">{data.title_en}</p>
        <h1 className="mt-1 text-2xl font-bold text-white">{data.title_ar}</h1>
        <p className="mt-3 text-sm text-slate-300">{data.description_ar}</p>
      </section>

      <section className="space-y-3">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <Award className="h-5 w-5" />
          المهارات المطلوبة في هذا المسار
        </h2>
        <div className="grid gap-3 md:grid-cols-2">
          {data.skills.map((s) => (
            <div key={s.skill_id} className="rounded-xl border border-slate-800 bg-athar-navy/60 p-4 space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-bold text-white">{s.name_ar}</span>
                <span className="rounded bg-athar-gold/15 px-2 py-0.5 text-xs text-athar-gold">
                  {s.priority === 'core' ? 'أساسية' : 'مفضلة'}
                </span>
              </div>
              <p className="text-xs text-athar-slate">{s.name_en} — المستوى المطلوب: {s.required_rubric_level}</p>
              {s.requires_practical_mastery && (
                <p className="text-xs text-amber-300 flex items-center gap-1">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  يتطلب إثبات إتقان عملي فردي موثق بمعيار تقييم
                </p>
              )}
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-bold text-athar-gold">معايير تقييم الإتقان العملي الفردي (Rubrics)</h2>
        <div className="space-y-3">
          {data.rubric_criteria.map((r) => (
            <div key={r.id} className="rounded-xl border border-slate-800 bg-athar-black/60 p-4 space-y-1">
              <h3 className="font-semibold text-white text-sm">{r.title_ar}</h3>
              <p className="text-xs text-slate-300">{r.criterion_description_ar}</p>
              <p className="text-xs text-athar-goldSoft">الحد الأدنى للإثبات: {r.minimum_passing_evidence}</p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
