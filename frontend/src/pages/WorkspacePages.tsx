import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { CaseItem, DashboardSummary, PageContext } from '../types';
import { CasePicker, ConfirmModal, LoadingBox, PaginationBar, ResultPanel, StatusBadge } from '../components/Common';
import { t } from '../i18n';

// 1. Investigation Dashboard
export function DashboardPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, setSelectedCaseId, navigate, notify } = ctx;
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [dueCount, setDueCount] = useState<number>(0);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [s, d] = await Promise.all([
        api.request<DashboardSummary>('/api/v1/dashboard/summary'),
        api.request<{ count: number }>('/api/v1/escalations/due'),
      ]);
      setSummary(s);
      setDueCount(d.count ?? 0);
    } catch (e) {
      notify(e instanceof Error ? e.message : 'Error', true);
    } finally {
      setLoading(false);
    }
  }, [api, notify]);

  useEffect(() => { void load(); }, [load]);

  return (
    <div>
      <div className="section-head">
        <div>
          <h2>{lang === 'ar' ? 'لوحة التحقيقات' : 'Investigation Dashboard'}</h2>
          <p className="muted">
            {lang === 'ar'
              ? 'جميع الإحصائيات مقروءة مباشرة من قاعدة البيانات وفق نطاق صلاحياتك (لا توجد أرقام افتراضية).'
              : 'All counts are queried live from the database within your authorized scope (no fabricated metrics).'}
          </p>
        </div>
        <button onClick={() => void load()} disabled={loading}>{t(lang, 'refresh')}</button>
      </div>
      {loading && <LoadingBox lang={lang} />}
      <div className="stats stats-6">
        <article><span>{lang === 'ar' ? 'القضايا' : 'Cases'}</span><strong>{summary?.cases ?? 0}</strong></article>
        <article><span>{lang === 'ar' ? 'الأدلة' : 'Evidence Items'}</span><strong>{summary?.evidence_items ?? 0}</strong></article>
        <article><span>{lang === 'ar' ? 'بلاغات المنصات' : 'Platform Reports'}</span><strong>{summary?.platform_reports ?? 0}</strong></article>
        <article><span>{lang === 'ar' ? 'الطلبات القانونية' : 'Legal Requests'}</span><strong>{summary?.legal_requests ?? 0}</strong></article>
        <article><span>{lang === 'ar' ? 'تحليلات بانتظار المراجعة' : 'Pending Reviews'}</span><strong>{summary?.pending_reviews ?? 0}</strong></article>
        <article><span>{lang === 'ar' ? 'متابعات تصعيد مستحقة' : 'Due Escalations'}</span><strong>{dueCount}</strong></article>
      </div>
      <h3>{lang === 'ar' ? 'أحدث القضايا المصرح بعرضها' : 'Recent Authorized Cases'}</h3>
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>{lang === 'ar' ? 'المرجع' : 'Reference'}</th>
              <th>{lang === 'ar' ? 'العنوان' : 'Title'}</th>
              <th>{lang === 'ar' ? 'التصنيف' : 'Category'}</th>
              <th>{lang === 'ar' ? 'الخطورة' : 'Severity'}</th>
              <th>{lang === 'ar' ? 'الحالة' : 'Status'}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {cases.map((c) => (
              <tr key={c.id}>
                <td>{c.reference}</td>
                <td>{c.title}</td>
                <td>{c.category}</td>
                <td><StatusBadge value={c.severity} /></td>
                <td><StatusBadge value={c.status} /></td>
                <td>
                  <button className="small" onClick={() => { setSelectedCaseId(c.id); navigate('case-detail'); }}>
                    {lang === 'ar' ? 'فتح' : 'Open'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {cases.length === 0 && <p className="muted empty">{t(lang, 'noCases')}</p>}
      </div>
    </div>
  );
}

// 2. Cases (Search, Filter, Pagination)
export function CasesPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, setSelectedCaseId, navigate, notify } = ctx;
  const [rows, setRows] = useState<CaseItem[]>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [q, setQ] = useState('');
  const [statusFilter, setStatusFilter] = useState('');
  const [severityFilter, setSeverityFilter] = useState('');
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: '15' });
      if (q.trim()) params.set('q', q.trim());
      if (statusFilter) params.set('status', statusFilter);
      if (severityFilter) params.set('severity', severityFilter);
      const res = await api.request<{ items: CaseItem[]; total: number }>(`/api/v1/cases?${params.toString()}`);
      setRows(res.items ?? []);
      setTotal(res.total ?? 0);
    } catch (e) {
      notify(e instanceof Error ? e.message : 'Error', true);
    } finally {
      setLoading(false);
    }
  }, [api, page, q, statusFilter, severityFilter, notify]);

  useEffect(() => { void load(); }, [load]);

  return (
    <div>
      <div className="section-head">
        <h2>{lang === 'ar' ? 'إدارة القضايا' : 'Cases'}</h2>
        <button onClick={() => navigate('create-case')}>{lang === 'ar' ? '+ قضية جديدة' : '+ New Case'}</button>
      </div>
      <div className="filter-bar">
        <input placeholder={t(lang, 'search')} value={q} onChange={(e) => { setPage(1); setQ(e.target.value); }} />
        <select value={statusFilter} onChange={(e) => { setPage(1); setStatusFilter(e.target.value); }}>
          <option value="">{lang === 'ar' ? 'كل الحالات' : 'All Statuses'}</option>
          {['NEW','TRIAGED','UNDER_INVESTIGATION','AWAITING_EVIDENCE','AWAITING_PLATFORM_RESPONSE','UNDER_LEGAL_REVIEW','ESCALATED','RESOLVED','CLOSED','REJECTED'].map((s) => (
            <option key={s} value={s}>{s}</option>
          ))}
        </select>
        <select value={severityFilter} onChange={(e) => { setPage(1); setSeverityFilter(e.target.value); }}>
          <option value="">{lang === 'ar' ? 'كل مستويات الخطورة' : 'All Severities'}</option>
          {['LOW','MEDIUM','HIGH','CRITICAL'].map((s) => <option key={s} value={s}>{s}</option>)}
        </select>
        <button className="secondary" onClick={() => void load()}>{t(lang, 'filter')}</button>
      </div>
      {loading && <LoadingBox lang={lang} />}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>{lang === 'ar' ? 'المرجع' : 'Reference'}</th>
              <th>{lang === 'ar' ? 'العنوان' : 'Title'}</th>
              <th>{lang === 'ar' ? 'التصنيف' : 'Category'}</th>
              <th>{lang === 'ar' ? 'الخطورة' : 'Severity'}</th>
              <th>{lang === 'ar' ? 'الحالة' : 'Status'}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.id}>
                <td>#{c.id}</td>
                <td>{c.reference}</td>
                <td>{c.title}</td>
                <td>{c.category}</td>
                <td><StatusBadge value={c.severity} /></td>
                <td><StatusBadge value={c.status} /></td>
                <td>
                  <button className="small" onClick={() => { setSelectedCaseId(c.id); navigate('case-detail'); }}>
                    {lang === 'ar' ? 'التفاصيل' : 'Details'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="muted empty">{t(lang, 'noCases')}</p>}
      </div>
      <PaginationBar page={page} pageSize={15} total={total} onPage={setPage} lang={lang} />
    </div>
  );
}

// 3. Create Case
export function CreateCasePage({ ctx }: { ctx: PageContext }) {
  const { api, me, lang, refreshGlobal, setSelectedCaseId, navigate, notify } = ctx;
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const payload = {
        reference: String(f.get('reference')),
        title: String(f.get('title')),
        description: String(f.get('description') ?? ''),
        category: String(f.get('category')),
        severity: String(f.get('severity')),
        priority: String(f.get('priority')),
      };
      const path = me.role === 'ROOT_OWNER' ? `/api/v1/institutions/${String(f.get('institution_id'))}/cases` : '/api/v1/cases';
      const created = await api.request<{ id: number; reference: string }>(path, { method: 'POST', body: JSON.stringify(payload) });
      notify(lang === 'ar' ? `تم إنشاء القضية ${created.reference}` : `Created case ${created.reference}`);
      await refreshGlobal();
      setSelectedCaseId(created.id);
      navigate('case-detail');
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Error', true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'إنشاء قضية تحقيق جديدة' : 'Create New Investigation Case'}</h2>
      <form className="form-grid" onSubmit={onSubmit}>
        {me.role === 'ROOT_OWNER' && (
          <label>{lang === 'ar' ? 'معرّف المؤسسة (إلزامي لـRoot Owner)' : 'Institution ID (required for Root Owner)'}
            <input name="institution_id" type="number" min="1" required />
          </label>
        )}
        <label>{lang === 'ar' ? 'الرقم المرجعي للقضية' : 'Case Reference'}<input name="reference" required minLength={4} placeholder="SMTII-2026-001" /></label>
        <label>{lang === 'ar' ? 'عنوان القضية' : 'Title'}<input name="title" required minLength={3} /></label>
        <label>{lang === 'ar' ? 'التصنيف' : 'Category'}
          <select name="category">
            {['THREAT','IMPERSONATION','HARASSMENT','DEFAMATION_POTENTIAL','EXTORTION','FRAUD','PRIVATE_INFORMATION_EXPOSURE','MISINFORMATION_REVIEW','OTHER'].map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </label>
        <label>{lang === 'ar' ? 'الخطورة' : 'Severity'}
          <select name="severity"><option>MEDIUM</option><option>LOW</option><option>HIGH</option><option>CRITICAL</option></select>
        </label>
        <label>{lang === 'ar' ? 'الأولوية' : 'Priority'}
          <select name="priority"><option>NORMAL</option><option>LOW</option><option>HIGH</option><option>URGENT</option></select>
        </label>
        <label className="wide">{lang === 'ar' ? 'وصف الحادثة والوقائع الأولية' : 'Description'}<textarea name="description" rows={4} /></label>
        <button disabled={busy}>{lang === 'ar' ? 'إنشاء القضية' : 'Create Case'}</button>
      </form>
    </div>
  );
}

// 4. Case Details (Overview, Status, Assignment, Transfer, Links, Closure, Notes, History)
export function CaseDetailPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, refreshGlobal, notify } = ctx;
  const [detail, setDetail] = useState<CaseItem | null>(null);
  const [notes, setNotes] = useState<Array<{ id: number; author_id: number; body: string; created_at: string }>>([]);
  const [links, setLinks] = useState<Array<{ id: number; source_case_id: number; target_case_id: number; link_type: string; reason: string }>>([]);
  const [history, setHistory] = useState<Array<{ id: number; actor_id: number; action: string; details: string; created_at: string }>>([]);
  const [confirmClose, setConfirmClose] = useState(false);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setDetail(null); return; }
    setBusy(true);
    try {
      const [d, l, h] = await Promise.all([
        api.request<CaseItem>(`/api/v1/cases/${selectedCaseId}`),
        api.request<{ items: typeof links }>(`/api/v1/cases/${selectedCaseId}/links`),
        api.request<{ items: typeof history }>(`/api/v1/cases/${selectedCaseId}/history`),
      ]);
      setDetail(d);
      setLinks(l.items ?? []);
      setHistory(h.items ?? []);
      try {
        const n = await api.request<{ items: typeof notes }>(`/api/v1/cases/${selectedCaseId}/notes`);
        setNotes(n.items ?? []);
      } catch {
        setNotes([]);
      }
    } catch (e) {
      notify(e instanceof Error ? e.message : 'Error', true);
    } finally {
      setBusy(false);
    }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  async function runAction(fn: () => Promise<unknown>, okMsg: string) {
    setBusy(true);
    try {
      await fn();
      notify(okMsg);
      await refreshGlobal();
      await load();
    } catch (e) {
      notify(e instanceof Error ? e.message : 'Error', true);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'تفاصيل القضية وإدارة دورة الحياة' : 'Case Details & Lifecycle'}</h2>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      {busy && <LoadingBox lang={lang} />}
      {detail && (
        <>
          <div className="detail-card">
            <div className="section-head">
              <div>
                <h3>{detail.reference} — {detail.title}</h3>
                <p className="muted">{detail.description || '—'}</p>
              </div>
              <div className="button-row">
                <StatusBadge value={detail.status} />
                <StatusBadge value={detail.severity} />
                <StatusBadge value={detail.priority} />
              </div>
            </div>
            <div className="meta-grid">
              <span>{lang === 'ar' ? 'المؤسسة' : 'Institution'}: #{detail.institution_id}</span>
              <span>{lang === 'ar' ? 'المحقق المسند' : 'Investigator'}: {detail.assigned_to_id ?? '—'}</span>
              <span>{lang === 'ar' ? 'المشرف' : 'Supervisor'}: {detail.supervisor_id ?? '—'}</span>
              <span>{lang === 'ar' ? 'المراجع القانوني' : 'Legal Reviewer'}: {detail.legal_reviewer_id ?? '—'}</span>
            </div>
          </div>

          <div className="form-grid">
            <form onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              void runAction(() => api.request(`/api/v1/cases/${detail.id}/status`, {
                method: 'PATCH', body: JSON.stringify({ status: f.get('status'), reason: f.get('reason') ?? '' }),
              }), lang === 'ar' ? 'تم تحديث حالة القضية' : 'Case status updated');
            }}>
              <h4>{lang === 'ar' ? 'تحديث الحالة' : 'Update Status'}</h4>
              <label>{lang === 'ar' ? 'الحالة الجديدة' : 'New Status'}
                <select name="status" defaultValue={detail.status}>
                  {['NEW','TRIAGED','UNDER_INVESTIGATION','AWAITING_EVIDENCE','AWAITING_PLATFORM_RESPONSE','UNDER_LEGAL_REVIEW','ESCALATED','RESOLVED','CLOSED','REJECTED'].map((s) => <option key={s}>{s}</option>)}
                </select>
              </label>
              <label>{lang === 'ar' ? 'السبب' : 'Reason'}<input name="reason" /></label>
              <button disabled={busy}>{lang === 'ar' ? 'حفظ الحالة' : 'Save Status'}</button>
            </form>

            <form onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const body: Record<string, unknown> = { reason: String(f.get('reason')) };
              for (const k of ['assigned_to_id', 'supervisor_id', 'legal_reviewer_id']) {
                const v = String(f.get(k) ?? '').trim();
                if (v) body[k] = Number(v);
              }
              void runAction(() => api.request(`/api/v1/cases/${detail.id}/assignment`, {
                method: 'PATCH', body: JSON.stringify(body),
              }), lang === 'ar' ? 'تم تحديث الإسناد' : 'Assignment saved');
            }}>
              <h4>{lang === 'ar' ? 'إسناد الفريق' : 'Team Assignment'}</h4>
              <label>{lang === 'ar' ? 'معرّف المحقق' : 'Investigator ID'}<input name="assigned_to_id" type="number" min="1" /></label>
              <label>{lang === 'ar' ? 'معرّف المشرف' : 'Supervisor ID'}<input name="supervisor_id" type="number" min="1" /></label>
              <label>{lang === 'ar' ? 'معرّف المراجع القانوني' : 'Legal Reviewer ID'}<input name="legal_reviewer_id" type="number" min="1" /></label>
              <label>{lang === 'ar' ? 'سبب الإسناد' : 'Reason'}<input name="reason" required minLength={5} /></label>
              <button disabled={busy}>{lang === 'ar' ? 'تحديث الإسناد' : 'Assign'}</button>
            </form>

            <form onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const body: Record<string, unknown> = { reason: String(f.get('reason')) };
              if (String(f.get('new_assigned_to_id') ?? '').trim()) body.new_assigned_to_id = Number(f.get('new_assigned_to_id'));
              if (String(f.get('new_supervisor_id') ?? '').trim()) body.new_supervisor_id = Number(f.get('new_supervisor_id'));
              void runAction(() => api.request(`/api/v1/cases/${detail.id}/transfer`, {
                method: 'POST', body: JSON.stringify(body),
              }), lang === 'ar' ? 'تم نقل القضية' : 'Case transferred');
            }}>
              <h4>{lang === 'ar' ? 'نقل القضية' : 'Transfer Case'}</h4>
              <label>{lang === 'ar' ? 'المحقق الجديد' : 'New Investigator ID'}<input name="new_assigned_to_id" type="number" min="1" /></label>
              <label>{lang === 'ar' ? 'المشرف الجديد' : 'New Supervisor ID'}<input name="new_supervisor_id" type="number" min="1" /></label>
              <label>{lang === 'ar' ? 'سبب النقل (10 أحرف على الأقل)' : 'Transfer Reason (min 10 chars)'}<input name="reason" required minLength={10} /></label>
              <button className="secondary" disabled={busy}>{lang === 'ar' ? 'تنفيذ النقل' : 'Transfer'}</button>
            </form>

            <form onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              void runAction(() => api.request(`/api/v1/cases/${detail.id}/links`, {
                method: 'POST',
                body: JSON.stringify({
                  target_case_id: Number(f.get('target_case_id')),
                  link_type: String(f.get('link_type')),
                  reason: String(f.get('reason')),
                }),
              }), lang === 'ar' ? 'تم ربط القضيتين' : 'Cases linked');
            }}>
              <h4>{lang === 'ar' ? 'ربط بقضية أخرى' : 'Link Related Case'}</h4>
              <label>{lang === 'ar' ? 'معرّف القضية المستهدفة' : 'Target Case ID'}<input name="target_case_id" type="number" min="1" required /></label>
              <label>{lang === 'ar' ? 'نوع الارتباط' : 'Link Type'}
                <select name="link_type"><option>RELATED</option><option>DUPLICATE</option><option>ESCALATION_OF</option><option>CAMPAIGN_LINK</option></select>
              </label>
              <label>{lang === 'ar' ? 'السبب' : 'Reason'}<input name="reason" required minLength={5} /></label>
              <button className="secondary" disabled={busy}>{lang === 'ar' ? 'ربط القضية' : 'Link Case'}</button>
            </form>
          </div>

          <div className="detail-card">
            <h4>{lang === 'ar' ? 'إغلاق القضية (فصل المهام)' : 'Case Closure (Separation of Duties)'}</h4>
            <form className="form-grid" onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              void runAction(() => api.request(`/api/v1/cases/${detail.id}/closure-request`, {
                method: 'POST', body: JSON.stringify({ reason: String(f.get('reason')) }),
              }), lang === 'ar' ? 'تم تقديم طلب الإغلاق' : 'Closure requested');
            }}>
              <label className="wide">{lang === 'ar' ? 'سبب الإغلاق (10 أحرف على الأقل)' : 'Closure Reason (min 10 chars)'}<input name="reason" required minLength={10} /></label>
              <button disabled={busy}>{lang === 'ar' ? 'طلب الإغلاق' : 'Request Closure'}</button>
              <button type="button" className="secondary" disabled={busy} onClick={() => setConfirmClose(true)}>
                {lang === 'ar' ? 'اعتماد الإغلاق (مشرف مستقل)' : 'Approve Closure (Independent Supervisor)'}
              </button>
            </form>
          </div>

          <div className="detail-card">
            <h4>{lang === 'ar' ? 'ملاحظات التحقيق الداخلية' : 'Internal Investigation Notes'} ({notes.length})</h4>
            <form className="form-grid" onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              const formEl = e.currentTarget;
              void runAction(async () => {
                await api.request(`/api/v1/cases/${detail.id}/notes`, { method: 'POST', body: JSON.stringify({ body: String(f.get('body')) }) });
                formEl.reset();
              }, lang === 'ar' ? 'تمت إضافة الملاحظة' : 'Note added');
            }}>
              <label className="wide">{lang === 'ar' ? 'ملاحظة جديدة' : 'New Note'}<textarea name="body" rows={2} required minLength={2} /></label>
              <button disabled={busy}>{lang === 'ar' ? 'إضافة ملاحظة' : 'Add Note'}</button>
            </form>
            {notes.map((n) => (
              <div key={n.id} className="note-item">
                <small className="muted">#{n.id} · actor #{n.author_id} · {n.created_at}</small>
                <p>{n.body}</p>
              </div>
            ))}
          </div>

          {links.length > 0 && (
            <div className="detail-card">
              <h4>{lang === 'ar' ? 'القضايا المرتبطة' : 'Linked Cases'}</h4>
              {links.map((lk) => <p key={lk.id}>#{lk.source_case_id} ↔ #{lk.target_case_id} ({lk.link_type}): {lk.reason}</p>)}
            </div>
          )}

          <div className="detail-card">
            <h4>{lang === 'ar' ? 'سجل تاريخ القضية' : 'Case History'} ({history.length})</h4>
            {history.slice(0, 15).map((h) => (
              <div key={h.id} className="note-item">
                <small className="muted">{h.created_at} · actor #{h.actor_id}</small>
                <div><StatusBadge value={h.action} /> <span>{h.details}</span></div>
              </div>
            ))}
          </div>
        </>
      )}
      <ConfirmModal
        open={confirmClose}
        title={lang === 'ar' ? 'تأكيد اعتماد إغلاق القضية' : 'Confirm Case Closure Approval'}
        message={lang === 'ar' ? 'سيتم إغلاق القضية رسمياً بعد التحقق من فصل المهام. هل تريد المتابعة؟' : 'This will officially close the case after verifying separation of duties. Proceed?'}
        onCancel={() => setConfirmClose(false)}
        onConfirm={() => {
          setConfirmClose(false);
          if (detail) {
            void runAction(() => api.request(`/api/v1/cases/${detail.id}/close-approval`, { method: 'POST' }),
              lang === 'ar' ? 'تم اعتماد إغلاق القضية' : 'Case closure approved');
          }
        }}
        lang={lang}
      />
    </div>
  );
}

// 5. Reported Accounts
export function AccountsPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setRows([]); return; }
    setBusy(true);
    try {
      const data = await api.request<Array<Record<string, unknown>>>(`/api/v1/cases/${selectedCaseId}/accounts`);
      setRows(Array.isArray(data) ? data : []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      await api.request(`/api/v1/cases/${selectedCaseId}/accounts`, {
        method: 'POST',
        body: JSON.stringify({
          platform: f.get('platform'), profile_url: f.get('profile_url'),
          public_id: f.get('public_id'), username: f.get('username') ?? '',
          display_name: f.get('display_name') ?? '', notes: f.get('notes') ?? '',
        }),
      });
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم تسجيل الحساب المبلّغ عنه' : 'Reported account registered');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'سجل الحسابات المبلّغ عنها' : 'Reported Accounts Registry'}</h2>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      <form className="form-grid" onSubmit={onSubmit}>
        <label>{lang === 'ar' ? 'المنصة' : 'Platform'}
          <select name="platform"><option>FACEBOOK</option><option>INSTAGRAM</option><option>X</option><option>TIKTOK</option><option>YOUTUBE</option><option>OTHER</option></select>
        </label>
        <label>{lang === 'ar' ? 'الرابط العام للملف' : 'Public Profile URL'}<input name="profile_url" type="url" required /></label>
        <label>{lang === 'ar' ? 'المعرّف العام' : 'Public ID'}<input name="public_id" required /></label>
        <label>{lang === 'ar' ? 'اسم المستخدم' : 'Username'}<input name="username" /></label>
        <label>{lang === 'ar' ? 'اسم العرض' : 'Display Name'}<input name="display_name" /></label>
        <label>{lang === 'ar' ? 'ملاحظات' : 'Notes'}<input name="notes" /></label>
        <button disabled={busy || !selectedCaseId}>{lang === 'ar' ? 'تسجيل الحساب' : 'Register Account'}</button>
      </form>
      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'المنصة' : 'Platform'}</th><th>{lang === 'ar' ? 'المعرّف العام' : 'Public ID'}</th><th>{lang === 'ar' ? 'اسم العرض' : 'Display Name'}</th><th>{lang === 'ar' ? 'التحقق' : 'Verification'}</th><th>{lang === 'ar' ? 'الانتحال' : 'Impersonation'}</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={String(r.id)}>
                <td>#{String(r.id)}</td><td>{String(r.platform)}</td><td>{String(r.public_id)}</td>
                <td>{String(r.display_name || '—')}</td><td><StatusBadge value={String(r.verification_status)} /></td>
                <td><StatusBadge value={String(r.impersonation_assessment)} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="muted empty">{t(lang, 'noRecords')}</p>}
      </div>
    </div>
  );
}

// 6. Public Posts
export function PublicPostsPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [result, setResult] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setRows([]); return; }
    setBusy(true);
    try {
      const data = await api.request<Array<Record<string, unknown>>>(`/api/v1/cases/${selectedCaseId}/public-content`);
      setRows(Array.isArray(data) ? data : []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const linksRaw = String(f.get('external_links') ?? '').split('\n').map((s) => s.trim()).filter(Boolean);
      const created = await api.request(`/api/v1/cases/${selectedCaseId}/public-content`, {
        method: 'POST',
        body: JSON.stringify({
          platform: f.get('platform'),
          content_type: f.get('content_type'),
          content_url: f.get('content_url'),
          text_excerpt: f.get('text_excerpt') ?? '',
          external_links: linksRaw,
          collection_method: 'INVESTIGATOR_SUBMITTED',
          collection_source: f.get('collection_source') || 'Manual Investigator Submission',
          collection_limitations: f.get('collection_limitations') || 'Investigator-submitted public record; not independently authenticated.',
        }),
      });
      setResult(created);
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم توثيق المحتوى العام' : 'Public content documented');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'تحليل وتوثيق المعلومات العامة' : 'Public Information & Posts'}</h2>
      <p className="warning">
        {lang === 'ar'
          ? 'يقبل النظام المعلومات العامة المقدمة من المحقق أو عبر واجهات API الرسمية المصرح بها فقط. لا يتجاوز إعدادات الخصوصية أو المصادقة أو CAPTCHA.'
          : 'Only lawfully collected public posts/comments/profiles via official APIs or investigator submission are recorded. Privacy settings, auth, and CAPTCHA are never bypassed.'}
      </p>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      <form className="form-grid" onSubmit={onSubmit}>
        <label>{lang === 'ar' ? 'المنصة' : 'Platform'}<input name="platform" required placeholder="X / Facebook / Instagram / YouTube / TikTok" /></label>
        <label>{lang === 'ar' ? 'نوع المحتوى' : 'Content Type'}
          <select name="content_type"><option>POST</option><option>COMMENT</option><option>PROFILE</option><option>IMAGE</option><option>LINK</option></select>
        </label>
        <label>{lang === 'ar' ? 'الرابط العام' : 'Public URL'}<input name="content_url" type="url" required /></label>
        <label>{lang === 'ar' ? 'مصدر الجمع' : 'Collection Source'}<input name="collection_source" defaultValue="Manual Investigator Submission" /></label>
        <label className="wide">{lang === 'ar' ? 'مقتطف المحتوى العام' : 'Public Text Excerpt'}<textarea name="text_excerpt" rows={3} /></label>
        <label className="wide">{lang === 'ar' ? 'روابط عامة مرفقة (رابط في كل سطر)' : 'External Public Links (one per line)'}<textarea name="external_links" rows={2} /></label>
        <label className="wide">{lang === 'ar' ? 'القيود والمحددات' : 'Collection Limitations'}<input name="collection_limitations" defaultValue="Investigator-submitted public record; not independently authenticated." /></label>
        <button disabled={busy || !selectedCaseId}>{lang === 'ar' ? 'حفظ المحتوى العام' : 'Save Public Content'}</button>
      </form>
      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'المنصة' : 'Platform'}</th><th>{lang === 'ar' ? 'النوع' : 'Type'}</th><th>{lang === 'ar' ? 'الرابط' : 'URL'}</th><th>{lang === 'ar' ? 'المصدر' : 'Source Status'}</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={String(r.id)}>
                <td>#{String(r.id)}</td><td>{String(r.platform)}</td><td>{String(r.content_type)}</td>
                <td dir="ltr">{String(r.content_url)}</td><td><StatusBadge value={String(r.source_status)} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="muted empty">{t(lang, 'noRecords')}</p>}
      </div>
      <ResultPanel data={result} lang={lang} />
    </div>
  );
}
