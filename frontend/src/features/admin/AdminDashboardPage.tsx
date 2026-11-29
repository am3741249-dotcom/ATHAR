import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Shield, CheckCircle2, FileCheck2, ClipboardList } from 'lucide-react';
import { FormEvent, useState } from 'react';
import { ApiClientError, apiFetch } from '../../shared/api/client';

interface RefPlanAdmin {
  id: string;
  title_ar: string;
  university_name_display: string;
  academic_year: string;
  collected_at: string;
  verification_status: string;
  is_published: boolean;
  is_demo: boolean;
}

interface PendingEvidence {
  id: string;
  title_ar: string;
  artifact_url_or_ref: string;
  evidence_type: string;
  verification_status: string;
}

interface AuditLogItem {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string;
  created_at: string;
}

export function AdminDashboardPage() {
  const qc = useQueryClient();
  const [msg, setMsg] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const [courseCode, setCourseCode] = useState('');
  const [courseAr, setCourseAr] = useState('');
  const [courseEn, setCourseEn] = useState('');
  const [courseCr, setCourseCr] = useState('3');
  const [courseTh, setCourseTh] = useState('2');
  const [coursePr, setCoursePr] = useState('1');

  const { data: plans } = useQuery({
    queryKey: ['admin-ref-plans'],
    queryFn: () => apiFetch<RefPlanAdmin[]>('/admin/reference-plans'),
  });

  const { data: evidences } = useQuery({
    queryKey: ['admin-pending-evidences'],
    queryFn: () => apiFetch<PendingEvidence[]>('/admin/practical-evidences?status_filter=pending_review'),
  });

  const { data: logs } = useQuery({
    queryKey: ['admin-audit-logs'],
    queryFn: () => apiFetch<AuditLogItem[]>('/admin/audit-logs?limit=20'),
  });

  const verifyPlanMut = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/admin/reference-plans/${id}/verify`, {
        method: 'POST',
        body: JSON.stringify({ review_notes: 'تم التحقق من المصدر عبر لوحة الإدارة' }),
      }),
    onSuccess: () => {
      setMsg('تم توثيق ومراجعة الخطة المرجعية.');
      setErr(null);
      qc.invalidateQueries({ queryKey: ['admin-ref-plans'] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : 'تعذر الاعتماد'),
  });

  const publishPlanMut = useMutation({
    mutationFn: (id: string) =>
      apiFetch(`/admin/reference-plans/${id}/publish`, { method: 'POST' }),
    onSuccess: () => {
      setMsg('تم نشر الخطة المرجعية بنجاح.');
      setErr(null);
      qc.invalidateQueries({ queryKey: ['admin-ref-plans'] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : 'تعذر النشر'),
  });

  const createCourseMut = useMutation({
    mutationFn: () =>
      apiFetch('/admin/courses', {
        method: 'POST',
        body: JSON.stringify({
          code: courseCode,
          title_ar: courseAr,
          title_en: courseEn || null,
          credit_hours: courseCr,
          theory_hours: courseTh,
          practical_hours: coursePr,
          is_demo: false,
        }),
      }),
    onSuccess: () => {
      setMsg('تمت إضافة المقرر وتسجيله في سجل التدقيق.');
      setErr(null);
      setCourseCode('');
      setCourseAr('');
      setCourseEn('');
      qc.invalidateQueries({ queryKey: ['admin-audit-logs'] });
    },
    onError: (e) => setErr(e instanceof ApiClientError ? e.message : 'تعذر إضافة المقرر'),
  });

  const reviewEvMut = useMutation({
    mutationFn: ({ id, status }: { id: string; status: 'verified' | 'rejected' }) =>
      apiFetch(`/admin/practical-evidences/${id}/review`, {
        method: 'PATCH',
        body: JSON.stringify({
          verification_status: status,
          evaluation_score: status === 'verified' ? 85 : 0,
          verifier_notes: status === 'verified' ? 'مستوفٍ لمعيار التقييم العملي' : 'غير مستوفٍ للمعيار',
        }),
      }),
    onSuccess: () => {
      setMsg('تم تحديث حالة الإثبات العملي.');
      qc.invalidateQueries({ queryKey: ['admin-pending-evidences'] });
      qc.invalidateQueries({ queryKey: ['admin-audit-logs'] });
    },
  });

  return (
    <div className="space-y-8">
      <div className="flex items-center gap-2 text-athar-gold">
        <Shield className="h-6 w-6" />
        <h1 className="text-2xl font-bold">لوحة تحكم المدير والحوكمة</h1>
      </div>

      {msg && <div className="rounded-lg border border-emerald-500/40 bg-emerald-950/40 p-3 text-sm text-emerald-200">{msg}</div>}
      {err && <div className="rounded-lg border border-red-500/40 bg-red-950/40 p-3 text-sm text-red-200">{err}</div>}

      <section className="rounded-2xl border border-slate-800 bg-athar-navy/70 p-6 space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <FileCheck2 className="h-5 w-5" />
          إدارة وحوكمة الخطط المرجعية
        </h2>
        <div className="space-y-3">
          {(plans || []).map((p) => (
            <div key={p.id} className="rounded-xl border border-slate-800 bg-athar-black/50 p-4 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h3 className="font-bold text-white text-sm">{p.title_ar}</h3>
                <p className="text-xs text-athar-slate">
                  {p.university_name_display} — السنة: {p.academic_year} — الحالة: {p.verification_status} — منشورة:{' '}
                  {p.is_published ? 'نعم' : 'لا'}
                </p>
              </div>
              <div className="flex gap-2">
                {p.verification_status !== 'verified' && (
                  <button
                    onClick={() => verifyPlanMut.mutate(p.id)}
                    className="rounded-lg border border-sky-500/40 px-3 py-1.5 text-xs text-sky-300 hover:bg-sky-950/40"
                  >
                    اعتماد الموثوقية
                  </button>
                )}
                {!p.is_published && (
                  <button
                    onClick={() => publishPlanMut.mutate(p.id)}
                    className="rounded-lg bg-athar-gold px-3 py-1.5 text-xs font-bold text-athar-black"
                  >
                    نشر للطلاب
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-2xl border border-slate-800 bg-athar-navy/70 p-6 space-y-4">
        <h2 className="text-lg font-bold text-athar-gold">إضافة مقرر جديد</h2>
        <form
          onSubmit={(e: FormEvent) => {
            e.preventDefault();
            createCourseMut.mutate();
          }}
          className="grid gap-3 md:grid-cols-3"
        >
          <input required value={courseCode} onChange={(e) => setCourseCode(e.target.value)} placeholder="الرمز (مثل IT305)" className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white" />
          <input required value={courseAr} onChange={(e) => setCourseAr(e.target.value)} placeholder="الاسم بالعربية" className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white" />
          <input value={courseEn} onChange={(e) => setCourseEn(e.target.value)} placeholder="الاسم بالإنجليزية" className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white" />
          <input type="number" step="0.5" value={courseCr} onChange={(e) => setCourseCr(e.target.value)} placeholder="الساعات المعتمدة" className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white" />
          <input type="number" step="0.5" value={courseTh} onChange={(e) => setCourseTh(e.target.value)} placeholder="الساعات النظرية" className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white" />
          <input type="number" step="0.5" value={coursePr} onChange={(e) => setCoursePr(e.target.value)} placeholder="الساعات العملية" className="rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white" />
          <button type="submit" className="md:col-span-3 rounded-lg bg-athar-gold px-4 py-2 text-sm font-bold text-athar-black">
            حفظ المقرر
          </button>
        </form>
      </section>

      <section className="rounded-2xl border border-slate-800 bg-athar-navy/70 p-6 space-y-3">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <CheckCircle2 className="h-5 w-5" />
          مراجعة إثباتات الإتقان العملي الفردي ({evidences?.length || 0})
        </h2>
        {(evidences || []).map((ev) => (
          <div key={ev.id} className="rounded-xl border border-slate-800 bg-athar-black/50 p-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h3 className="font-bold text-white text-sm">{ev.title_ar}</h3>
              <p className="text-xs text-athar-slate">{ev.artifact_url_or_ref}</p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => reviewEvMut.mutate({ id: ev.id, status: 'verified' })}
                className="rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-bold text-white"
              >
                توثيق الإتقان
              </button>
              <button
                onClick={() => reviewEvMut.mutate({ id: ev.id, status: 'rejected' })}
                className="rounded-lg border border-red-500/40 px-3 py-1.5 text-xs text-red-300"
              >
                رفض
              </button>
            </div>
          </div>
        ))}
      </section>

      <section className="rounded-2xl border border-slate-800 bg-athar-navy/70 p-6 space-y-3">
        <h2 className="flex items-center gap-2 text-lg font-bold text-athar-gold">
          <ClipboardList className="h-5 w-5" />
          أحدث سجلات التدقيق (Audit Logs)
        </h2>
        <div className="space-y-1.5 text-xs">
          {(logs || []).map((l) => (
            <div key={l.id} className="flex justify-between rounded bg-athar-black/50 px-3 py-2 text-slate-300">
              <span>{l.action} — {l.entity_type}</span>
              <span className="text-athar-slate">{new Date(l.created_at).toLocaleString('ar-SA')}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
