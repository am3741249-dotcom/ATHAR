import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { AlertTriangle, CheckCircle2, FileBarChart2, ShieldCheck, ExternalLink } from 'lucide-react';
import { FormEvent, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ApiClientError, apiFetch } from '../../shared/api/client';

interface ReportSummary {
  id: string;
  status: string;
  alignment_computable: boolean;
  plan_alignment_score: string | null;
  theoretical_coverage_score: string | null;
  practical_curriculum_score: string | null;
  individual_mastery_score: string | null;
  created_at: string;
}

interface ReportDetail extends ReportSummary {
  insufficient_data_reason_ar: string | null;
  mandatory_alignment_score: string | null;
  elective_alignment_score: string | null;
  metrics_breakdown_json: Record<string, string | number>;
  summary_ar: string | null;
  course_comparisons: Array<{
    id: string;
    requirement_type: string | null;
    match_status: string;
    match_method: string;
    credited_hours_applied: string;
    explanation_ar: string;
  }>;
  skill_assessments: Array<{
    id: string;
    skill_id: string;
    skill_name_ar: string;
    theoretical_curriculum_coverage: string;
    practical_curriculum_coverage: string;
    verified_individual_mastery: string;
    gap_severity: string;
    explanation_ar: string;
  }>;
  recommendations: Array<{
    id: string;
    resource_title_ar: string;
    resource_url: string;
    resource_provider: string;
    priority_rank: number;
    target_gap_axis: string;
    reason_ar: string;
  }>;
}

interface SkillOption {
  id: string;
  name_ar: string;
  rubrics: Array<{ id: string; title_ar: string; minimum_passing_evidence: string }>;
}

export function ReportsListPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['my-reports'],
    queryFn: () => apiFetch<ReportSummary[]>('/reports'),
  });

  if (isLoading) return <div className="py-8 text-center text-athar-slate">جارٍ تحميل التقارير...</div>;

  return (
    <div className="space-y-6">
      <h1 className="flex items-center gap-2 text-2xl font-bold text-athar-gold">
        <FileBarChart2 className="h-6 w-6" />
        تقارير التحليل المحفوظة
      </h1>
      {(!data || data.length === 0) ? (
        <div className="rounded-xl border border-slate-800 bg-athar-navy/40 p-6 text-sm text-athar-slate">
          لا توجد تقارير محفوظة بعد.{' '}
          <Link to="/study-plan" className="text-athar-gold underline">
            ارفع خطتك الدراسية للبدء
          </Link>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {data.map((r) => (
            <Link
              key={r.id}
              to={`/reports/${r.id}`}
              className="rounded-xl border border-slate-800 bg-athar-navy/70 p-5 hover:border-athar-gold/50 transition space-y-2"
            >
              <div className="flex items-center justify-between">
                <span className="text-xs text-athar-slate">{new Date(r.created_at).toLocaleString('ar-SA')}</span>
                <span className="rounded bg-athar-gold/15 px-2 py-0.5 text-xs text-athar-gold">
                  {r.alignment_computable ? `توافق: ${r.plan_alignment_score}%` : 'بيانات غير كافية'}
                </span>
              </div>
              <div className="grid grid-cols-3 gap-2 pt-2 text-xs">
                <div>نظري: {r.theoretical_coverage_score ?? '—'}%</div>
                <div>عملي منهج: {r.practical_curriculum_score ?? '—'}%</div>
                <div>إتقان فردي: {r.individual_mastery_score ?? '—'}%</div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}

export function ReportDetailPage() {
  const { reportId = '' } = useParams<{ reportId: string }>();
  const qc = useQueryClient();
  const [skillId, setSkillId] = useState('');
  const [rubricId, setRubricId] = useState('');
  const [evTitle, setEvTitle] = useState('');
  const [evUrl, setEvUrl] = useState('');
  const [evMsg, setEvMsg] = useState<string | null>(null);

  const { data: report, isLoading, isError } = useQuery({
    queryKey: ['report', reportId],
    queryFn: () => apiFetch<ReportDetail>(`/reports/${reportId}`),
  });

  const { data: skills } = useQuery({
    queryKey: ['skills-list'],
    queryFn: () => apiFetch<SkillOption[]>('/skills'),
  });

  const submitEvMut = useMutation({
    mutationFn: () =>
      apiFetch('/practical-evidences', {
        method: 'POST',
        body: JSON.stringify({
          skill_id: skillId,
          rubric_criterion_id: rubricId,
          evidence_type: 'capstone_project',
          title_ar: evTitle,
          artifact_url_or_ref: evUrl,
        }),
      }),
    onSuccess: () => {
      setEvMsg('تم إرسال الإثبات العملي للمراجعة وفق معيار التقييم.');
      setEvTitle('');
      setEvUrl('');
      qc.invalidateQueries({ queryKey: ['report', reportId] });
    },
    onError: (err) => {
      setEvMsg(err instanceof ApiClientError ? err.message : 'تعذر إرسال الإثبات.');
    },
  });

  if (isLoading) return <div className="py-8 text-center text-athar-slate">جارٍ تحميل التقرير...</div>;
  if (isError || !report) {
    return <div className="rounded-xl border border-red-500/40 p-4 text-red-200">التقرير غير موجود أو لا تملك صلاحية الوصول إليه.</div>;
  }

  const selectedSkill = skills?.find((s) => s.id === skillId);

  return (
    <div className="space-y-8">
      <section className="rounded-2xl border border-athar-gold/30 bg-athar-navy/80 p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h1 className="text-2xl font-bold text-athar-gold">تقرير التحليل الأكاديمي والمهاري</h1>
          <span className="text-xs text-athar-slate">{new Date(report.created_at).toLocaleString('ar-SA')}</span>
        </div>

        {!report.alignment_computable ? (
          <div className="flex items-start gap-3 rounded-xl border border-amber-500/40 bg-amber-950/30 p-4 text-sm text-amber-200">
            <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400" />
            <div>
              <strong>لم تُحسب نسبة التوافق لعدم كفاية البيانات:</strong> {report.insufficient_data_reason_ar}
            </div>
          </div>
        ) : (
          <>
            <p className="text-sm text-slate-200 leading-relaxed">{report.summary_ar}</p>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div className="rounded-xl border border-athar-gold/30 bg-athar-black/60 p-4">
                <div className="text-xs text-athar-slate">توافق الخطة الكلي</div>
                <div className="mt-1 text-2xl font-bold text-athar-gold">{report.plan_alignment_score}%</div>
                <div className="text-[11px] text-slate-400 mt-1">
                  إجباري: {report.mandatory_alignment_score ?? '—'}% | اختياري: {report.elective_alignment_score ?? '—'}%
                </div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/60 p-4">
                <div className="text-xs text-athar-slate">قيد الدراسة حاليًا</div>
                <div className="mt-1 text-2xl font-bold text-white">
                  {report.metrics_breakdown_json.in_progress_credits ?? 0} س
                </div>
                <div className="text-[11px] text-slate-400 mt-1">غير مضافة للمنجز المحقق</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/60 p-4">
                <div className="text-xs text-athar-slate">التغطية النظرية بالمنهج</div>
                <div className="mt-1 text-2xl font-bold text-sky-300">{report.theoretical_coverage_score ?? '—'}%</div>
              </div>
              <div className="rounded-xl border border-slate-800 bg-athar-black/60 p-4">
                <div className="text-xs text-athar-slate">التغطية العملية بالمنهج</div>
                <div className="mt-1 text-2xl font-bold text-amber-300">{report.practical_curriculum_score ?? '—'}%</div>
                <div className="text-[11px] text-slate-400 mt-1">تعرّض معملي فقط</div>
              </div>
              <div className="rounded-xl border border-emerald-500/30 bg-athar-black/60 p-4">
                <div className="text-xs text-athar-slate">الإتقان الفردي الموثق</div>
                <div className="mt-1 text-2xl font-bold text-emerald-300">{report.individual_mastery_score ?? '—'}%</div>
                <div className="text-[11px] text-slate-400 mt-1">بمشاريع/اختبارات معتمدة</div>
              </div>
            </div>
          </>
        )}
      </section>

      {report.skill_assessments.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-athar-gold">تقييم المهارات (الفصل الثلاثي المستقل)</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {report.skill_assessments.map((sa) => (
              <div key={sa.id} className="rounded-xl border border-slate-800 bg-athar-navy/60 p-4 space-y-2">
                <div className="flex items-center justify-between">
                  <h3 className="font-bold text-white">{sa.skill_name_ar}</h3>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-athar-goldSoft">
                    فجوة: {sa.gap_severity}
                  </span>
                </div>
                <div className="grid grid-cols-3 gap-2 text-xs">
                  <div className="rounded bg-athar-black/60 p-2">
                    <span className="text-athar-slate block">نظري منهج</span>
                    <strong className="text-sky-300">{sa.theoretical_curriculum_coverage}</strong>
                  </div>
                  <div className="rounded bg-athar-black/60 p-2">
                    <span className="text-athar-slate block">عملي منهج</span>
                    <strong className="text-amber-300">{sa.practical_curriculum_coverage}</strong>
                  </div>
                  <div className="rounded bg-athar-black/60 p-2">
                    <span className="text-athar-slate block">إتقان فردي</span>
                    <strong className="text-emerald-300">{sa.verified_individual_mastery}</strong>
                  </div>
                </div>
                <p className="text-xs text-slate-300">{sa.explanation_ar}</p>
              </div>
            ))}
          </div>
        </section>
      )}

      {report.course_comparisons.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-athar-gold">تفاصيل مقارنة المقررات والأدلة</h2>
          <div className="overflow-x-auto rounded-xl border border-slate-800">
            <table className="w-full text-right text-xs md:text-sm">
              <thead className="bg-athar-navy text-athar-goldSoft">
                <tr>
                  <th className="p-3">الحالة</th>
                  <th className="p-3">طريقة المطابقة</th>
                  <th className="p-3">الساعات المحتسبة</th>
                  <th className="p-3">التفسير والدليل</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800 bg-athar-black/40">
                {report.course_comparisons.map((c) => (
                  <tr key={c.id}>
                    <td className="p-3 font-mono text-athar-gold">{c.match_status}</td>
                    <td className="p-3">{c.match_method}</td>
                    <td className="p-3">{c.credited_hours_applied}</td>
                    <td className="p-3 text-slate-300">{c.explanation_ar}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {report.recommendations.length > 0 && (
        <section className="space-y-3">
          <h2 className="text-lg font-bold text-athar-gold">التوصيات ومصادر التعلم</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {report.recommendations.map((rec) => (
              <a
                key={rec.id}
                href={rec.resource_url}
                target="_blank"
                rel="noreferrer"
                className="rounded-xl border border-slate-800 bg-athar-navy/60 p-4 hover:border-athar-gold/40 transition flex items-start justify-between gap-3"
              >
                <div className="space-y-1">
                  <span className="text-xs text-athar-goldSoft">{rec.resource_provider} — {rec.target_gap_axis}</span>
                  <h3 className="font-bold text-white text-sm">{rec.resource_title_ar}</h3>
                  <p className="text-xs text-slate-300">{rec.reason_ar}</p>
                </div>
                <ExternalLink className="h-4 w-4 shrink-0 text-athar-gold" />
              </a>
            ))}
          </div>
        </section>
      )}

      <section className="rounded-2xl border border-emerald-500/30 bg-athar-navy/50 p-6 space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-emerald-300">
          <ShieldCheck className="h-5 w-5" />
          تقديم دليل إتقان عملي فردي (مشروع / اختبار موثق)
        </h2>
        {evMsg && (
          <p className="flex items-center gap-2 text-xs text-emerald-200">
            <CheckCircle2 className="h-4 w-4" /> {evMsg}
          </p>
        )}
        <form
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            submitEvMut.mutate();
          }}
          className="grid gap-3 md:grid-cols-2"
        >
          <select
            required
            value={skillId}
            onChange={(e) => {
              setSkillId(e.target.value);
              const sk = skills?.find((s) => s.id === e.target.value);
              setRubricId(sk?.rubrics?.[0]?.id || '');
            }}
            className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
          >
            <option value="">اختر المهارة...</option>
            {(skills || []).map((s) => (
              <option key={s.id} value={s.id}>
                {s.name_ar}
              </option>
            ))}
          </select>

          <select
            required
            value={rubricId}
            onChange={(e) => setRubricId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
          >
            <option value="">اختر معيار التقييم...</option>
            {(selectedSkill?.rubrics || []).map((r) => (
              <option key={r.id} value={r.id}>
                {r.title_ar}
              </option>
            ))}
          </select>

          <input
            required
            value={evTitle}
            onChange={(e) => setEvTitle(e.target.value)}
            placeholder="عنوان المشروع أو الاختبار العملي"
            className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
          />
          <input
            required
            value={evUrl}
            onChange={(e) => setEvUrl(e.target.value)}
            placeholder="رابط المستودع أو مرجع التقييم الموثق"
            className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
          />
          <button
            type="submit"
            disabled={submitEvMut.isPending}
            className="md:col-span-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-bold text-white hover:bg-emerald-500"
          >
            إرسال الإثبات العملي للمراجعة
          </button>
        </form>
      </section>
    </div>
  );
}
