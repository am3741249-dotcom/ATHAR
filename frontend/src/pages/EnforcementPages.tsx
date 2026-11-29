import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { PageContext } from '../types';
import { CasePicker, LoadingBox, ResultPanel, StatusBadge } from '../components/Common';
import { t } from '../i18n';

// 12. Platform Reports
export function PlatformReportsPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [reports, setReports] = useState<Array<Record<string, unknown>>>([]);
  const [adapters, setAdapters] = useState<Array<Record<string, unknown>>>([]);
  const [pkg, setPkg] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    try {
      try {
        const ad = await api.request<{ adapters: Array<Record<string, unknown>> }>('/api/v1/platform-adapters');
        setAdapters(ad.adapters ?? []);
      } catch { /* role may not view adapters */ }
      if (selectedCaseId) {
        const r = await api.request<Array<Record<string, unknown>>>(`/api/v1/cases/${selectedCaseId}/platform-reports`);
        setReports(Array.isArray(r) ? r : []);
      } else {
        setReports([]);
      }
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      await api.request(`/api/v1/cases/${selectedCaseId}/platform-reports`, {
        method: 'POST',
        body: JSON.stringify({
          platform: f.get('platform'), report_category: f.get('category'),
          account_url: f.get('account_url') ?? '', content_url: f.get('content_url') ?? '',
          policy_category: f.get('policy') ?? '',
        }),
      });
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم إنشاء مسودة بلاغ المنصة' : 'Platform report drafted');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'بلاغات منصات التواصل الاجتماعي' : 'Social Media Platform Reports'}</h2>
      {adapters.length > 0 && (
        <div className="adapter-grid">
          {adapters.map((a) => (
            <div key={String(a.platform)} className="detail-card">
              <strong>{String(a.display_name)}</strong>
              <div><StatusBadge value={String(a.submission_mode)} /></div>
              <small className="muted">{a.api_configured ? 'API Configured' : 'Manual Official Portal'}</small>
            </div>
          ))}
        </div>
      )}
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      <form className="form-grid" onSubmit={onCreate}>
        <label>{lang === 'ar' ? 'المنصة' : 'Platform'}
          <select name="platform"><option>Meta</option><option>Facebook</option><option>Instagram</option><option>X</option><option>TikTok</option><option>YouTube</option></select>
        </label>
        <label>{lang === 'ar' ? 'فئة البلاغ' : 'Report Category'}<input name="category" required /></label>
        <label>{lang === 'ar' ? 'رابط الحساب' : 'Account URL'}<input name="account_url" type="url" /></label>
        <label>{lang === 'ar' ? 'رابط المحتوى' : 'Content URL'}<input name="content_url" type="url" /></label>
        <label className="wide">{lang === 'ar' ? 'فئة سياسة المنصة' : 'Platform Policy Category'}<input name="policy" /></label>
        <div className="button-row">
          <button disabled={busy || !selectedCaseId}>{lang === 'ar' ? 'إنشاء مسودة بلاغ' : 'Draft Platform Report'}</button>
          <button type="button" className="secondary" disabled={busy} onClick={() => void api.request('/api/v1/platform-reports/no-response').then(setPkg).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'رصد عدم الاستجابة (SLA)' : 'Monitor No-Response SLA'}
          </button>
        </div>
      </form>
      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'المنصة' : 'Platform'}</th><th>{lang === 'ar' ? 'الفئة' : 'Category'}</th><th>{lang === 'ar' ? 'الحالة' : 'Status'}</th><th>{lang === 'ar' ? 'المرجع الرسمي' : 'Official Ref'}</th><th></th></tr></thead>
          <tbody>
            {reports.map((r) => (
              <tr key={String(r.id)}>
                <td>#{String(r.id)}</td><td>{String(r.platform)}</td><td>{String(r.category)}</td>
                <td><StatusBadge value={String(r.status)} /></td><td>{String(r.official_reference || '—')}</td>
                <td>
                  <button className="small secondary" onClick={() => void api.request(`/api/v1/platform-reports/${r.id}/prepare-package`, { method: 'POST' }).then(setPkg).catch((e) => notify(e.message, true))}>
                    {lang === 'ar' ? 'تجهيز حزمة التقديم' : 'Prepare Package'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {reports.length === 0 && <p className="muted empty">{t(lang, 'noRecords')}</p>}
      </div>
      <ResultPanel data={pkg} lang={lang} />
    </div>
  );
}

// 13. Platform Responses
export function PlatformResponsesPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, notify } = ctx;
  const [result, setResult] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function onSubmit(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const id = Number(f.get('report_id'));
      const status = String(f.get('status'));
      const res = await api.request(`/api/v1/platform-reports/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({
          status,
          official_reference: String(f.get('official_reference') ?? ''),
          response_notes: String(f.get('response_notes') ?? ''),
          outcome_verified: ['CONTENT_REMOVED', 'ACCOUNT_RESTRICTED', 'ACCOUNT_DISABLED'].includes(status),
          response_evidence_id: Number(f.get('response_evidence_id')) || null,
        }),
      });
      setResult(res);
      notify(lang === 'ar' ? 'تم تحديث حالة ورد البلاغ' : 'Platform report updated');
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'تتبع ردود المنصات والاعتماد والاستئناف' : 'Platform Responses, Approval & Appeals'}</h2>
      <p className="warning">
        {lang === 'ar'
          ? 'حالات الإزالة أو تعطيل الحساب تتطلب ملاحظات ودليل استجابة موثق من قناة رسمية معتمدة؛ لا يُسمح بفبركة نتائج المنصات.'
          : 'Terminal enforcement outcomes require verified official response evidence; platform outcomes are never fabricated.'}
      </p>
      <form className="form-grid" onSubmit={onSubmit}>
        <label>{lang === 'ar' ? 'معرّف البلاغ' : 'Platform Report ID'}<input name="report_id" type="number" min="1" required /></label>
        <label>{lang === 'ar' ? 'الحالة الجديدة' : 'New Status'}
          <select name="status">
            {['READY_FOR_REVIEW','APPROVED','SUBMITTED','UNDER_REVIEW','NO_RESPONSE','REJECTED','APPEAL_SUBMITTED','ESCALATED','CONTENT_REMOVED','ACCOUNT_RESTRICTED','ACCOUNT_DISABLED','NO_ACTION','CLOSED'].map((s) => <option key={s}>{s}</option>)}
          </select>
        </label>
        <label>{lang === 'ar' ? 'الرقم المرجعي الرسمي من المنصة' : 'Official Platform Reference'}<input name="official_reference" /></label>
        <label>{lang === 'ar' ? 'معرّف دليل الاستجابة (للنتائج المتحققة)' : 'Response Evidence ID'}<input name="response_evidence_id" type="number" min="1" /></label>
        <label className="wide">{lang === 'ar' ? 'ملاحظات الرد أو الاستئناف' : 'Response / Appeal Notes'}<textarea name="response_notes" rows={3} /></label>
        <button disabled={busy}>{lang === 'ar' ? 'حفظ التحديث' : 'Record Update'}</button>
      </form>
      <ResultPanel data={result} lang={lang} />
    </div>
  );
}

// 14. Legal Escalations
export function LegalEscalationsPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [due, setDue] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setRows([]); return; }
    setBusy(true);
    try {
      const data = await api.request<Array<Record<string, unknown>>>(`/api/v1/cases/${selectedCaseId}/escalations`);
      setRows(Array.isArray(data) ? data : []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      await api.request(`/api/v1/cases/${selectedCaseId}/escalations`, {
        method: 'POST',
        body: JSON.stringify({
          destination: f.get('destination'), reason: f.get('reason'),
          followup_interval_hours: Number(f.get('followup_interval_hours')) || 72,
          next_followup_at: String(f.get('next_followup_at') || '') || null,
        }),
      });
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم إنشاء سجل التصعيد' : 'Escalation created');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'التصعيد القانوني ومتابعة المهل' : 'Legal Escalations & Follow-up Tracking'}</h2>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      <form className="form-grid" onSubmit={onCreate}>
        <label>{lang === 'ar' ? 'جهة التصعيد' : 'Destination'}<input name="destination" required /></label>
        <label>{lang === 'ar' ? 'فترة المتابعة (بالساعات)' : 'Follow-up Interval (hours)'}<input name="followup_interval_hours" type="number" defaultValue="72" min="1" /></label>
        <label>{lang === 'ar' ? 'موعد المتابعة القادم (ISO اختياري)' : 'Next Follow-up (ISO optional)'}<input name="next_followup_at" placeholder="2026-12-01T10:00:00Z" /></label>
        <label className="wide">{lang === 'ar' ? 'سبب التصعيد' : 'Escalation Reason'}<textarea name="reason" required minLength={10} rows={3} /></label>
        <div className="button-row">
          <button disabled={busy || !selectedCaseId}>{lang === 'ar' ? 'إنشاء تصعيد' : 'Create Escalation'}</button>
          <button type="button" className="secondary" onClick={() => void api.request('/api/v1/escalations/due').then(setDue).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'عرض المتابعات المستحقة' : 'Show Due Follow-ups'}
          </button>
        </div>
      </form>
      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'الجهة' : 'Destination'}</th><th>{lang === 'ar' ? 'الحالة' : 'Status'}</th><th>{lang === 'ar' ? 'المتابعة القادمة' : 'Next Follow-up'}</th><th>{lang === 'ar' ? 'السبب' : 'Reason'}</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={String(r.id)}>
                <td>#{String(r.id)}</td><td>{String(r.destination)}</td>
                <td><StatusBadge value={String(r.status)} /></td><td>{String(r.next_followup_at || '—')}</td>
                <td>{String(r.reason)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ResultPanel data={due} lang={lang} />
    </div>
  );
}

// 15. Attribution & Lawful Disclosure Requests
export function AttributionRequestsPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [result, setResult] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setRows([]); return; }
    setBusy(true);
    try {
      const data = await api.request<Array<Record<string, unknown>>>(`/api/v1/cases/${selectedCaseId}/legal-requests`);
      setRows(Array.isArray(data) ? data : []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const evIds = String(f.get('evidence_ids') ?? '').split(',').map((s) => Number(s.trim())).filter((n) => n > 0);
      const res = await api.request(`/api/v1/cases/${selectedCaseId}/legal-requests`, {
        method: 'POST',
        body: JSON.stringify({
          request_type: f.get('type'), account_identifier: f.get('identifier'),
          legal_basis: f.get('basis'), requesting_authority: f.get('authority'),
          destination: f.get('destination'), requested_categories: f.get('categories') ?? '',
          court_order_reference: f.get('court_order_reference') ?? '',
          international_coop_ref: f.get('international_coop_ref') ?? '',
          evidence_ids: evIds,
        }),
      });
      setResult(res);
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم إنشاء مسودة الطلب القانوني' : 'Legal request drafted');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  async function onDecide(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const res = await api.request(`/api/v1/legal-requests/${Number(f.get('request_id'))}/decision`, {
        method: 'POST',
        body: JSON.stringify({ decision: f.get('decision'), approval_authority: f.get('approval_authority'), notes: f.get('notes') }),
      });
      setResult(res);
      notify(lang === 'ar' ? 'تم تسجيل قرار الاعتماد القانوني' : 'Legal decision recorded');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  async function onUpdate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const res = await api.request(`/api/v1/legal-requests/${Number(f.get('request_id'))}`, {
        method: 'PATCH',
        body: JSON.stringify({
          status: f.get('status'), reference_number: f.get('reference_number') ?? '',
          response_classification: f.get('response_classification'),
          response_notes: f.get('response_notes') ?? '',
          response_evidence_id: Number(f.get('response_evidence_id')) || null,
          retention_deadline: String(f.get('retention_deadline') || '') || null,
        }),
      });
      setResult(res);
      notify(lang === 'ar' ? 'تم تحديث الطلب القانوني' : 'Legal request updated');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'طلبات الإسناد القانونية وحفظ البيانات والإفصاح المشروع' : 'Lawful Attribution, Preservation & Disclosure Requests'}</h2>
      <p className="warning">
        {lang === 'ar'
          ? 'تتبع قانوني رسمي فقط (حفظ بيانات، أوامر قضائية، تعاون دولي). لا يحتوي النظام على أي أدوات اختراق أو استخراج IP غير مصرح به.'
          : 'Lawful request tracking only (preservation, court orders, international cooperation). No hacking, spyware, or unauthorized private-data extraction exists.'}
      </p>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      <form className="form-grid" onSubmit={onCreate}>
        <label>{lang === 'ar' ? 'نوع الطلب' : 'Request Type'}
          <select name="type"><option>PRESERVATION</option><option>LAWFUL_DISCLOSURE</option><option>COURT_ORDER</option><option>LAW_ENFORCEMENT</option><option>INTERNATIONAL_COOPERATION</option></select>
        </label>
        <label>{lang === 'ar' ? 'معرّف الحساب العام' : 'Public Account Identifier'}<input name="identifier" required /></label>
        <label>{lang === 'ar' ? 'الجهة الطالبة' : 'Requesting Authority'}<input name="authority" required /></label>
        <label>{lang === 'ar' ? 'الجهة المستلمة' : 'Destination'}<input name="destination" required /></label>
        <label>{lang === 'ar' ? 'مرجع الأمر القضائي (اختياري)' : 'Court Order Ref'}<input name="court_order_reference" /></label>
        <label>{lang === 'ar' ? 'مرجع التعاون الدولي (اختياري)' : 'International Coop Ref'}<input name="international_coop_ref" /></label>
        <label className="wide">{lang === 'ar' ? 'الأساس القانوني (20 حرفاً على الأقل)' : 'Legal Basis (min 20 chars)'}<input name="basis" required minLength={20} /></label>
        <label>{lang === 'ar' ? 'معرّفات الأدلة المرتبطة' : 'Associated Evidence IDs'}<input name="evidence_ids" placeholder="1, 2" /></label>
        <label>{lang === 'ar' ? 'فئات البيانات المطلوبة' : 'Requested Categories'}<input name="categories" /></label>
        <div className="button-row">
          <button disabled={busy || !selectedCaseId}>{lang === 'ar' ? 'إنشاء مسودة طلب قانوني' : 'Draft Legal Request'}</button>
          <button type="button" className="secondary" onClick={() => void api.request('/api/v1/legal-requests/retention-due').then(setResult).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'مراجعة مهل الاحتفاظ' : 'Check Retention Deadlines'}
          </button>
        </div>
      </form>

      <div className="form-grid">
        <form onSubmit={onDecide}>
          <h4>{lang === 'ar' ? 'قرار الاعتماد القانوني المستقل' : 'Independent Legal Approval'}</h4>
          <label>{lang === 'ar' ? 'معرّف الطلب' : 'Request ID'}<input name="request_id" type="number" min="1" required /></label>
          <label>{lang === 'ar' ? 'القرار' : 'Decision'}<select name="decision"><option>APPROVED</option><option>REJECTED</option></select></label>
          <label>{lang === 'ar' ? 'جهة الاعتماد' : 'Approval Authority'}<input name="approval_authority" required /></label>
          <label>{lang === 'ar' ? 'الملاحظات' : 'Notes'}<input name="notes" required minLength={5} /></label>
          <button disabled={busy}>{lang === 'ar' ? 'تسجيل القرار' : 'Record Decision'}</button>
        </form>

        <form onSubmit={onUpdate}>
          <h4>{lang === 'ar' ? 'تحديث التقديم والرد المستلم' : 'Submission & Response Recording'}</h4>
          <label>{lang === 'ar' ? 'معرّف الطلب' : 'Request ID'}<input name="request_id" type="number" min="1" required /></label>
          <label>{lang === 'ar' ? 'الحالة' : 'Status'}<select name="status"><option>SUBMITTED</option><option>ACKNOWLEDGED</option><option>RESPONSE_RECEIVED</option><option>UNDER_LEGAL_REVIEW</option><option>CLOSED</option></select></label>
          <label>{lang === 'ar' ? 'رقم المرجع الرسمي' : 'Official Reference'}<input name="reference_number" /></label>
          <label>{lang === 'ar' ? 'تصنيف البيانات المستلمة' : 'Response Classification'}<select name="response_classification"><option>NOT_RECEIVED</option><option>METADATA</option><option>SUBSCRIBER_DATA</option><option>CONTENT_DATA</option><option>OTHER_RESTRICTED</option><option>NONE</option></select></label>
          <label>{lang === 'ar' ? 'معرّف دليل الرد' : 'Response Evidence ID'}<input name="response_evidence_id" type="number" min="1" /></label>
          <label>{lang === 'ar' ? 'مهلة الاحتفاظ (ISO)' : 'Retention Deadline (ISO)'}<input name="retention_deadline" placeholder="2027-06-01T00:00:00Z" /></label>
          <label>{lang === 'ar' ? 'ملاحظات الرد' : 'Response Notes'}<input name="response_notes" /></label>
          <button disabled={busy}>{lang === 'ar' ? 'حفظ التحديث' : 'Update Request'}</button>
        </form>
      </div>

      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'النوع' : 'Type'}</th><th>{lang === 'ar' ? 'الحساب' : 'Account'}</th><th>{lang === 'ar' ? 'الحالة' : 'Status'}</th><th>{lang === 'ar' ? 'المرجع' : 'Ref'}</th><th>{lang === 'ar' ? 'التصنيف' : 'Classification'}</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={String(r.id)}>
                <td>#{String(r.id)}</td><td>{String(r.request_type)}</td><td>{String(r.account_identifier)}</td>
                <td><StatusBadge value={String(r.status)} /></td><td>{String(r.reference_number || '—')}</td>
                <td>{String(r.response_classification)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ResultPanel data={result} lang={lang} />
    </div>
  );
}

// 16. Intelligence Correlation
export function CorrelationPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [data, setData] = useState<{ correlations?: Array<Record<string, unknown>>; documented_correlations?: Array<Record<string, unknown>> } | null>(null);
  const [result, setResult] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setData(null); return; }
    setBusy(true);
    try {
      const res = await api.request<typeof data>(`/api/v1/cases/${selectedCaseId}/correlations`);
      setData(res);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const evIds = String(f.get('evidence_ids') ?? '').split(',').map((s) => Number(s.trim())).filter((n) => n > 0);
      const res = await api.request('/api/v1/correlations', {
        method: 'POST',
        body: JSON.stringify({
          source_case_id: Number(selectedCaseId),
          target_case_id: Number(f.get('target_case_id')),
          correlation_type: f.get('correlation_type'),
          evidence_ids: evIds,
          reason: f.get('reason'),
          confidence: Number(f.get('confidence')) || 50,
          limitations: f.get('limitations') || 'Correlation is not identity proof.',
        }),
      });
      setResult(res);
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم توثيق الارتباط الاستخباراتي' : 'Correlation documented');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  async function onReview(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const res = await api.request(`/api/v1/correlations/${Number(f.get('correlation_id'))}/review`, {
        method: 'PATCH',
        body: JSON.stringify({ reviewer_status: f.get('reviewer_status'), notes: f.get('notes') }),
      });
      setResult(res);
      notify(lang === 'ar' ? 'تمت مراجعة الارتباط' : 'Correlation reviewed');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'ارتباط الاستخبارات المبني على الأدلة' : 'Evidence-Based Intelligence Correlation'}</h2>
      <p className="warning">
        {lang === 'ar'
          ? 'الارتباط يشير إلى تكرار مؤشرات عامة فقط، وليس دليلاً على الهوية أو التنسيق أو الملكية المشتركة.'
          : 'Correlation indicates repeated public records only. Correlation is NOT identity proof.'}
      </p>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      {busy && <LoadingBox lang={lang} />}
      <div className="form-grid">
        <form onSubmit={onCreate}>
          <h4>{lang === 'ar' ? 'توثيق ارتباط بين قضيتين' : 'Document Case Correlation'}</h4>
          <label>{lang === 'ar' ? 'القضية المرتبطة' : 'Target Case ID'}<input name="target_case_id" type="number" min="1" required /></label>
          <label>{lang === 'ar' ? 'نوع الارتباط' : 'Correlation Type'}
            <select name="correlation_type">
              <option>REPEATED_PUBLIC_IDENTIFIER</option><option>REPEATED_PUBLIC_URL</option>
              <option>REPEATED_PUBLIC_LINK</option><option>REPEATED_CONTENT_REFERENCE</option>
              <option>REPEATED_IMPERSONATION_INDICATOR</option><option>DOCUMENTED_PUBLIC_CAMPAIGN</option>
            </select>
          </label>
          <label>{lang === 'ar' ? 'الثقة (%)' : 'Confidence (%)'}<input name="confidence" type="number" min="0" max="100" defaultValue="60" /></label>
          <label>{lang === 'ar' ? 'معرّفات الأدلة' : 'Evidence IDs'}<input name="evidence_ids" placeholder="1, 2" /></label>
          <label>{lang === 'ar' ? 'سبب الارتباط' : 'Reason'}<input name="reason" required minLength={10} /></label>
          <button disabled={busy || !selectedCaseId}>{lang === 'ar' ? 'توثيق الارتباط' : 'Save Correlation'}</button>
        </form>

        <form onSubmit={onReview}>
          <h4>{lang === 'ar' ? 'مراجعة واعتماد الارتباط (فصل المهام)' : 'Review Correlation (Separation of Duties)'}</h4>
          <label>{lang === 'ar' ? 'معرّف الارتباط' : 'Correlation ID'}<input name="correlation_id" type="number" min="1" required /></label>
          <label>{lang === 'ar' ? 'الحالة' : 'Status'}<select name="reviewer_status"><option>APPROVED</option><option>REJECTED</option></select></label>
          <label>{lang === 'ar' ? 'ملاحظات المراجع' : 'Review Notes'}<input name="notes" required minLength={5} /></label>
          <button disabled={busy}>{lang === 'ar' ? 'حفظ المراجعة' : 'Submit Review'}</button>
        </form>
      </div>
      {data && <ResultPanel data={data} lang={lang} />}
      <ResultPanel data={result} lang={lang} />
    </div>
  );
}

// 17. Investigation Timeline
export function TimelinePage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [items, setItems] = useState<Array<{ event_type: string; timestamp: string; actor_id: number | null; description: string }>>([]);
  const [filter, setFilter] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setItems([]); return; }
    setBusy(true);
    try {
      const res = await api.request<{ items: typeof items }>(`/api/v1/cases/${selectedCaseId}/timeline`);
      setItems(res.items ?? []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  const filtered = filter.trim()
    ? items.filter((x) => `${x.event_type} ${x.description}`.toLowerCase().includes(filter.trim().toLowerCase()))
    : items;

  return (
    <div>
      <h2>{lang === 'ar' ? 'الخط الزمني للتحقيق' : 'Investigation Timeline'}</h2>
      <div className="filter-bar">
        <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
        <input placeholder={t(lang, 'search')} value={filter} onChange={(e) => setFilter(e.target.value)} />
        <button className="secondary" disabled={!selectedCaseId || busy} onClick={() => void load()}>{t(lang, 'refresh')}</button>
      </div>
      {busy && <LoadingBox lang={lang} />}
      <div className="timeline-list">
        {filtered.map((ev, i) => (
          <div key={i} className="timeline-item">
            <div className="timeline-meta">
              <StatusBadge value={ev.event_type} />
              <small className="muted">{ev.timestamp} {ev.actor_id ? `· actor #${ev.actor_id}` : ''}</small>
            </div>
            <p>{ev.description}</p>
          </div>
        ))}
        {filtered.length === 0 && <p className="muted empty">{t(lang, 'noRecords')}</p>}
      </div>
    </div>
  );
}
