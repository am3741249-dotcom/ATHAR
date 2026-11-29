import { useQuery } from '@tanstack/react-query';
import { Search } from 'lucide-react';
import { useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { apiFetch } from '../../shared/api/client';

interface SearchResponse {
  query: string;
  total: number;
  items: Array<{
    entity_type: string;
    id: string;
    slug_or_code: string;
    title_ar: string;
    title_en: string | null;
    subtitle_ar: string | null;
    score: number;
  }>;
}

const TYPE_LABELS: Record<string, string> = {
  major: 'تخصص',
  course: 'مقرر',
  skill: 'مهارة',
  career_path: 'مسار مهني',
};

export function SearchPage() {
  const [params, setParams] = useSearchParams();
  const q = params.get('q') || '';
  const [selectedType, setSelectedType] = useState<string>('majors,courses,skills,career_paths');

  const { data, isFetching } = useQuery({
    queryKey: ['search', q, selectedType],
    queryFn: () =>
      apiFetch<SearchResponse>(`/search?q=${encodeURIComponent(q)}&types=${encodeURIComponent(selectedType)}`),
    enabled: q.trim().length > 0,
  });

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="flex items-center gap-2 text-2xl font-bold text-athar-gold">
          <Search className="h-6 w-6" />
          البحث الشامل
        </h1>
        <div className="flex flex-wrap gap-2 text-xs">
          {[
            { label: 'الكل', value: 'majors,courses,skills,career_paths' },
            { label: 'التخصصات', value: 'majors' },
            { label: 'المقررات', value: 'courses' },
            { label: 'المهارات', value: 'skills' },
            { label: 'المسارات المهنية', value: 'career_paths' },
          ].map((f) => (
            <button
              key={f.value}
              onClick={() => setSelectedType(f.value)}
              className={`rounded-lg px-3 py-1.5 border ${
                selectedType === f.value
                  ? 'border-athar-gold bg-athar-gold text-athar-black font-bold'
                  : 'border-slate-700 bg-athar-navy text-slate-300'
              }`}
            >
              {f.label}
            </button>
          ))}
        </div>
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          const form = new FormData(e.currentTarget);
          const val = String(form.get('q') || '').trim();
          if (val) setParams({ q: val });
        }}
        className="flex gap-2"
      >
        <input
          name="q"
          defaultValue={q}
          placeholder="ابحث بالعربية أو الإنجليزية عن تخصص، رمز مقرر، مهارة، أو مسار مهني..."
          className="flex-1 rounded-xl border border-slate-700 bg-athar-navy px-4 py-2.5 text-sm text-white focus:border-athar-gold focus:outline-none"
        />
        <button className="rounded-xl bg-athar-gold px-5 py-2.5 text-sm font-bold text-athar-black">
          بحث
        </button>
      </form>

      {isFetching && <p className="text-sm text-athar-slate">جارٍ البحث...</p>}

      {data && (
        <div className="space-y-3">
          <p className="text-xs text-athar-slate">
            عدد النتائج لـ "{data.query}": {data.total}
          </p>
          {data.items.length === 0 ? (
            <div className="rounded-xl border border-slate-800 bg-athar-navy/40 p-6 text-center text-sm text-athar-slate">
              لا توجد نتائج مطابقة.
            </div>
          ) : (
            <div className="grid gap-3">
              {data.items.map((item) => {
                const targetLink =
                  item.entity_type === 'major'
                    ? `/majors/${item.slug_or_code}`
                    : item.entity_type === 'career_path'
                      ? `/career-paths/${item.slug_or_code}`
                      : '/majors/information-technology';
                return (
                  <Link
                    key={`${item.entity_type}-${item.id}`}
                    to={targetLink}
                    className="rounded-xl border border-slate-800 bg-athar-navy/60 p-4 hover:border-athar-gold/40 transition flex items-start justify-between gap-4"
                  >
                    <div>
                      <span className="inline-block rounded bg-athar-gold/15 px-2 py-0.5 text-xs text-athar-gold mb-1">
                        {TYPE_LABELS[item.entity_type] || item.entity_type}
                      </span>
                      <h3 className="font-bold text-white">{item.title_ar}</h3>
                      {item.title_en && <p className="text-xs text-athar-goldSoft">{item.title_en}</p>}
                      {item.subtitle_ar && <p className="mt-1 text-xs text-slate-300">{item.subtitle_ar}</p>}
                    </div>
                    <span className="text-xs font-mono text-athar-slate">{item.slug_or_code}</span>
                  </Link>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
