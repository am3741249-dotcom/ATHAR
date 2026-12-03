import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, FileUp, Plus, Trash2, AlertCircle, Play } from 'lucide-react';
import { FormEvent, useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ApiClientError, apiFetch } from '../../shared/api/client';

interface MajorItem {
  id: string;
  slug: string;
  name_ar: string;
}

interface RefPlanItem {
  id: string;
  title_ar: string;
  university_name_display: string;
  academic_year: string;
  total_credits: number;
}

interface CareerPathItem {
  id: string;
  slug: string;
  title_ar: string;
}

interface ExtractedCourse {
  id: string;
  raw_code: string | null;
  raw_title: string;
  raw_credits: string | null;
  raw_status: 'passed' | 'in_progress' | 'remaining' | 'unknown';
  source_page: number;
  source_snippet: string;
  snippet_verified_in_pdf: boolean;
  extraction_confidence: string;
  student_verified: boolean;
}

interface UploadedPlan {
  id: string;
  major_id: string;
  original_filename: string;
  page_count: number | null;
  extraction_status: string;
  error_message_ar: string | null;
  created_at: string;
  extracted_courses: ExtractedCourse[];
}

interface EditableRow {
  id?: string;
  raw_code: string;
  raw_title: string;
  raw_credits: string;
  raw_status: 'passed' | 'in_progress' | 'remaining' | 'unknown';
  source_page: number;
  source_snippet: string;
  snippet_verified_in_pdf: boolean;
}

export function PlanWorkspacePage() {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const requestedMajorId = searchParams.get('major') || '';
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [majorId, setMajorId] = useState('');
  const [activePlanId, setActivePlanId] = useState<string | null>(null);
  const [rows, setRows] = useState<EditableRow[]>([]);
  const [refPlanId, setRefPlanId] = useState('');
  const [careerPathId, setCareerPathId] = useState('');
  const [feedback, setFeedback] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const { data: majors } = useQuery({
    queryKey: ['majors'],
    queryFn: () => apiFetch<MajorItem[]>('/majors'),
  });

  const { data: plans } = useQuery({
    queryKey: ['my-plans'],
    queryFn: () => apiFetch<UploadedPlan[]>('/plans'),
  });

  const { data: refPlans } = useQuery({
    queryKey: ['published-ref-plans'],
    queryFn: () => apiFetch<RefPlanItem[]>('/reference-plans'),
  });

  const { data: careerPaths } = useQuery({
    queryKey: ['career-paths'],
    queryFn: () => apiFetch<CareerPathItem[]>('/career-paths'),
  });

  useEffect(() => {
    if (!majors?.length || majorId) return;
    if (requestedMajorId && majors.some((m) => m.id === requestedMajorId)) {
      setMajorId(requestedMajorId);
    } else {
      setMajorId(majors[0].id);
    }
  }, [majors, majorId, requestedMajorId]);

  useEffect(() => {
    if (refPlans?.length && !refPlanId) setRefPlanId(refPlans[0].id);
  }, [refPlans, refPlanId]);

  useEffect(() => {
    if (plans?.length && !activePlanId) {
      setActivePlanId(plans[0].id);
    }
  }, [plans, activePlanId]);

  const activePlan = plans?.find((p) => p.id === activePlanId) || null;

  useEffect(() => {
    if (activePlan) {
      setRows(
        activePlan.extracted_courses.map((ec) => ({
          id: ec.id,
          raw_code: ec.raw_code || '',
          raw_title: ec.raw_title,
          raw_credits: ec.raw_credits || '3',
          raw_status: ec.raw_status,
          source_page: ec.source_page,
          source_snippet: ec.source_snippet,
          snippet_verified_in_pdf: ec.snippet_verified_in_pdf,
        })),
      );
    } else {
      setRows([]);
    }
  }, [activePlan?.id, activePlan?.extracted_courses.length]);

  const uploadMut = useMutation({
    mutationFn: async () => {
      if (!selectedFile || !majorId) throw new Error('اختر ملف PDF والتخصص أولاً.');
      const fd = new FormData();
      fd.append('major_id', majorId);
      fd.append('sync_extract', 'true');
      fd.append('file', selectedFile);
      return apiFetch<{ plan_id: string }>('/plans/upload', {
        method: 'POST',
        body: fd,
      });
    },
    onSuccess: (res) => {
      setErrorMsg(null);
      setFeedback('تم رفع الملف واستخراج المقررات. يرجى مراجعتها واعتمادها أدناه.');
      setActivePlanId(res.plan_id);
      qc.invalidateQueries({ queryKey: ['my-plans'] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : 'فشل رفع الملف.');
    },
  });

  const verifyMut = useMutation({
    mutationFn: async () => {
      if (!activePlan) return;
      return apiFetch<UploadedPlan>(`/plans/${activePlan.id}/extracted-courses`, {
        method: 'PATCH',
        body: JSON.stringify({
          approve_all: true,
          courses: rows.map((r) => ({
            id: r.id || null,
            action: 'upsert',
            raw_code: r.raw_code || null,
            raw_title: r.raw_title,
            raw_credits: r.raw_credits ? Number(r.raw_credits) : null,
            raw_status: r.raw_status,
            source_page: r.source_page,
            source_snippet: r.source_snippet || 'إدخال/تعديل يدوي',
          })),
        }),
      });
    },
    onSuccess: () => {
      setErrorMsg(null);
      setFeedback('تم اعتماد المقررات بنجاح. يمكنك الآن تشغيل التحليل.');
      qc.invalidateQueries({ queryKey: ['my-plans'] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : 'تعذر حفظ واعتماد المقررات.');
    },
  });

  const analyzeMut = useMutation({
    mutationFn: async () => {
      if (!activePlan || !refPlanId) throw new Error('اختر الخطة المرجعية.');
      return apiFetch<{ id: string }>(`/plans/${activePlan.id}/analyze`, {
        method: 'POST',
        body: JSON.stringify({
          reference_plan_id: refPlanId,
          career_path_id: careerPathId || null,
        }),
      });
    },
    onSuccess: (report) => {
      qc.invalidateQueries({ queryKey: ['my-reports'] });
      navigate(`/reports/${report.id}`);
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : 'تعذر تشغيل التحليل.');
    },
  });

  function onUploadSubmit(e: FormEvent) {
    e.preventDefault();
    setFeedback(null);
    setErrorMsg(null);
    uploadMut.mutate();
  }

  return (
    <div className="space-y-8">
      <section className="rounded-2xl border border-athar-gold/30 bg-athar-navy/80 p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h1 className="flex items-center gap-2 text-xl font-bold text-athar-gold">
              <FileUp className="h-5 w-5" />
              <span>خدمة تحليل الخطة الدراسية (PDF نصي)</span>
            </h1>
            <p className="mt-1 text-xs md:text-sm text-slate-300">
              ارفع ملف خطتك الدراسية بصيغة PDF نصي لاستخراج المقررات ومراجعتها واعتمادها، ثم مقارنتها بالخطة المرجعية لتحديد الفجوات المهارية.
            </p>
          </div>
          <div className="flex flex-wrap gap-2 text-[11px]">
            <span className="rounded-lg border border-cyan-500/30 bg-cyan-950/40 px-2.5 py-1 text-cyan-200">
              الصيغة المدعومة: PDF نصي (.pdf)
            </span>
            <span className="rounded-lg border border-athar-gold/30 bg-athar-black/60 px-2.5 py-1 text-athar-goldSoft">
              الحد الأقصى: 10MB • 40 صفحة
            </span>
          </div>
        </div>
        {errorMsg && (
          <div className="mb-4 flex items-center gap-2 rounded-lg border border-red-500/40 bg-red-950/50 p-3 text-sm text-red-200">
            <AlertCircle className="h-4 w-4 shrink-0" />
            {errorMsg}
          </div>
        )}
        {feedback && (
          <div className="mb-4 flex items-center gap-2 rounded-lg border border-emerald-500/40 bg-emerald-950/40 p-3 text-sm text-emerald-200">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            {feedback}
          </div>
        )}
        <form onSubmit={onUploadSubmit} className="grid gap-4 md:grid-cols-3 items-end">
          <div>
            <label className="block text-xs text-slate-300 mb-1">التخصص</label>
            <select
              value={majorId}
              onChange={(e) => setMajorId(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-sm text-white"
            >
              {(majors || []).map((m) => (
                <option key={m.id} value={m.id}>
                  {m.name_ar}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs text-slate-300 mb-1">ملف الخطة (PDF بحد أقصى 10MB)</label>
            <input
              type="file"
              accept=".pdf,application/pdf"
              required
              onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              className="w-full rounded-lg border border-slate-700 bg-athar-black px-3 py-1.5 text-xs text-slate-200"
            />
          </div>
          <button
            type="submit"
            disabled={uploadMut.isPending}
            className="rounded-lg bg-athar-gold px-4 py-2.5 text-sm font-bold text-athar-black hover:bg-athar-goldSoft disabled:opacity-60"
          >
            {uploadMut.isPending ? 'جارٍ الرفع والاستخراج...' : 'رفع واستخراج المقررات'}
          </button>
        </form>
      </section>

      {plans && plans.length > 0 && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="text-lg font-bold text-white">خططك المرفوعة ومراجعة المقررات</h2>
            <select
              value={activePlanId || ''}
              onChange={(e) => setActivePlanId(e.target.value)}
              className="rounded-lg border border-slate-700 bg-athar-navy px-3 py-2 text-xs text-white"
            >
              {plans.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.original_filename} ({p.extraction_status})
                </option>
              ))}
            </select>
          </div>

          {activePlan?.extraction_status === 'scanned_unsupported' && (
            <div className="rounded-xl border border-amber-500/40 bg-amber-950/30 p-4 text-sm text-amber-200">
              {activePlan.error_message_ar}
            </div>
          )}

          {activePlan && (
            <div className="rounded-2xl border border-slate-800 bg-athar-navy/60 p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h3 className="font-bold text-athar-gold">جدول مراجعة واعتماد المقررات المستخرجة</h3>
                  <p className="text-xs text-athar-slate">
                    راجع الرمز، الاسم، الساعات، وحالة الاجتياز بجانب الاقتباس الأصلي من ملف PDF قبل التحليل.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() =>
                    setRows((prev) => [
                      ...prev,
                      {
                        raw_code: '',
                        raw_title: '',
                        raw_credits: '3',
                        raw_status: 'passed',
                        source_page: 1,
                        source_snippet: 'إضافة يدوية من الطالب',
                        snippet_verified_in_pdf: false,
                      },
                    ])
                  }
                  className="inline-flex items-center gap-1 rounded-lg border border-athar-gold/40 px-3 py-1.5 text-xs text-athar-gold hover:bg-athar-gold/10"
                >
                  <Plus className="h-3.5 w-3.5" /> إضافة مقرر يدويًا
                </button>
              </div>

              <div className="overflow-x-auto rounded-xl border border-slate-800">
                <table className="w-full text-right text-xs md:text-sm">
                  <thead className="bg-athar-black text-athar-goldSoft">
                    <tr>
                      <th className="p-2.5">الرمز</th>
                      <th className="p-2.5">اسم المقرر</th>
                      <th className="p-2.5">الساعات</th>
                      <th className="p-2.5">الحالة</th>
                      <th className="p-2.5">الدليل النصي والصفحة</th>
                      <th className="p-2.5">حذف</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800">
                    {rows.map((r, idx) => (
                      <tr key={idx} className="bg-athar-black/40">
                        <td className="p-2">
                          <input
                            value={r.raw_code}
                            onChange={(e) => {
                              const next = [...rows];
                              next[idx].raw_code = e.target.value;
                              setRows(next);
                            }}
                            className="w-24 rounded border border-slate-700 bg-athar-black px-2 py-1 text-xs text-white"
                          />
                        </td>
                        <td className="p-2">
                          <input
                            value={r.raw_title}
                            onChange={(e) => {
                              const next = [...rows];
                              next[idx].raw_title = e.target.value;
                              setRows(next);
                            }}
                            className="w-full min-w-[160px] rounded border border-slate-700 bg-athar-black px-2 py-1 text-xs text-white"
                          />
                        </td>
                        <td className="p-2">
                          <input
                            type="number"
                            step="0.5"
                            min="0.5"
                            value={r.raw_credits}
                            onChange={(e) => {
                              const next = [...rows];
                              next[idx].raw_credits = e.target.value;
                              setRows(next);
                            }}
                            className="w-16 rounded border border-slate-700 bg-athar-black px-2 py-1 text-xs text-white"
                          />
                        </td>
                        <td className="p-2">
                          <select
                            value={r.raw_status}
                            onChange={(e) => {
                              const next = [...rows];
                              next[idx].raw_status = e.target.value as EditableRow['raw_status'];
                              setRows(next);
                            }}
                            className="rounded border border-slate-700 bg-athar-black px-2 py-1 text-xs text-white"
                          >
                            <option value="passed">مجتاز (passed)</option>
                            <option value="in_progress">قيد الدراسة</option>
                            <option value="remaining">متبقي</option>
                            <option value="unknown">غير محدد</option>
                          </select>
                        </td>
                        <td className="p-2 text-xs text-athar-slate max-w-xs">
                          <div className="flex items-center gap-1.5">
                            <span className="rounded bg-athar-navyLight px-1.5 py-0.5 text-[11px] text-athar-goldSoft">
                              ص {r.source_page}
                            </span>
                            {r.snippet_verified_in_pdf && (
                              <span className="text-emerald-400 text-[11px]">مطابق للنص الأصلي</span>
                            )}
                          </div>
                          <p className="truncate mt-1" title={r.source_snippet}>
                            {r.source_snippet}
                          </p>
                        </td>
                        <td className="p-2 text-center">
                          <button
                            type="button"
                            onClick={() => setRows((prev) => prev.filter((_, i) => i !== idx))}
                            className="text-red-400 hover:text-red-300"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="flex flex-wrap items-end justify-between gap-4 pt-3 border-t border-slate-800">
                <button
                  type="button"
                  disabled={rows.length === 0 || verifyMut.isPending}
                  onClick={() => verifyMut.mutate()}
                  className="rounded-lg border border-athar-gold bg-athar-navyLight px-4 py-2 text-sm font-bold text-athar-gold hover:bg-athar-gold/15 disabled:opacity-50"
                >
                  {verifyMut.isPending ? 'جارٍ الاعتماد...' : '1. اعتماد المقررات'}
                </button>

                <div className="flex flex-wrap items-end gap-3">
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">الخطة المرجعية للمقارنة</label>
                    <select
                      value={refPlanId}
                      onChange={(e) => setRefPlanId(e.target.value)}
                      className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
                    >
                      {(refPlans || []).map((rp) => (
                        <option key={rp.id} value={rp.id}>
                          {rp.title_ar} ({rp.academic_year})
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs text-slate-300 mb-1">المسار المهني (اختياري)</label>
                    <select
                      value={careerPathId}
                      onChange={(e) => setCareerPathId(e.target.value)}
                      className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
                    >
                      <option value="">مهارات التخصص العامة</option>
                      {(careerPaths || []).map((cp) => (
                        <option key={cp.id} value={cp.id}>
                          {cp.title_ar}
                        </option>
                      ))}
                    </select>
                  </div>
                  <button
                    type="button"
                    disabled={analyzeMut.isPending || !refPlanId}
                    onClick={() => analyzeMut.mutate()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-athar-gold px-5 py-2 text-sm font-bold text-athar-black hover:bg-athar-goldSoft disabled:opacity-50"
                  >
                    <Play className="h-4 w-4" />
                    {analyzeMut.isPending ? 'جارٍ التحليل...' : '2. تشغيل التحليل وإصدار التقرير'}
                  </button>
                </div>
              </div>
            </div>
          )}
        </section>
      )}
    </div>
  );
}
