import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { PageContext } from '../types';
import { CasePicker, LoadingBox, PaginationBar, ResultPanel, StatusBadge } from '../components/Common';
import { t } from '../i18n';

// 7. Evidence Vault
export function EvidenceVaultPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [manifest, setManifest] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setRows([]); return; }
    setBusy(true);
    try {
      const res = await api.request<{ items: Array<Record<string, unknown>>; total: number }>(
        `/api/v1/cases/${selectedCaseId}/evidence?page=${page}&page_size=15`
      );
      setRows(res.items ?? []);
      setTotal(res.total ?? 0);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, page, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onUpload(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const file = f.get('file');
      if (!(file instanceof File)) return;
      const form = new FormData();
      form.append('file', file);
      form.append('source_url', String(f.get('source_url') ?? ''));
      const res = await api.request(`/api/v1/cases/${selectedCaseId}/evidence`, { method: 'POST', body: form });
      setManifest(res);
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم رفع الدليل وتشفيره وحساب SHA-256' : 'Evidence uploaded, encrypted (AES-GCM), and SHA-256 recorded');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'خزنة الأدلة الرقمية المشفّرة' : 'Encrypted Digital Evidence Vault'}</h2>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      <form className="form-grid" onSubmit={onUpload}>
        <label>{lang === 'ar' ? 'ملف الدليل' : 'Evidence File'}
          <input name="file" type="file" required accept="image/png,image/jpeg,image/webp,application/pdf,text/plain,text/html,application/json" />
        </label>
        <label>{lang === 'ar' ? 'رابط المصدر العام (اختياري)' : 'Public Source URL (optional)'}<input name="source_url" type="url" /></label>
        <button disabled={busy || !selectedCaseId}>{lang === 'ar' ? 'رفع وفحص وحساب SHA-256' : 'Upload, Scan & Encrypt'}</button>
      </form>
      {busy && <LoadingBox lang={lang} />}
      <div className="table-wrap">
        <table>
          <thead>
            <tr>
              <th>ID</th><th>{lang === 'ar' ? 'الملف' : 'Filename'}</th><th>MIME</th>
              <th>SHA-256</th><th>{lang === 'ar' ? 'التخزين / WORM' : 'Storage / WORM'}</th>
              <th>{lang === 'ar' ? 'فحص البرمجيات' : 'AV Scan'}</th><th>{lang === 'ar' ? 'إجراءات' : 'Actions'}</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={String(r.id)}>
                <td>#{String(r.id)}</td>
                <td>{String(r.filename)}</td>
                <td>{String(r.mime_type)}</td>
                <td dir="ltr"><code>{String(r.sha256).slice(0, 16)}…</code></td>
                <td>{String(r.storage_backend)} {r.worm_immutable ? '(WORM)' : '(Non-WORM)'}</td>
                <td><StatusBadge value={String(r.malware_scan_status)} /></td>
                <td className="button-row">
                  <button className="small" onClick={() => void api.download(`/api/v1/evidence/${r.id}/download`, String(r.filename)).catch((e) => notify(e.message, true))}>
                    {lang === 'ar' ? 'تنزيل' : 'Download'}
                  </button>
                  <button className="small secondary" onClick={() => void api.request(`/api/v1/evidence/${r.id}/manifest`).then(setManifest).catch((e) => notify(e.message, true))}>
                    {lang === 'ar' ? 'بيان الدليل' : 'Manifest'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 && <p className="muted empty">{t(lang, 'noRecords')}</p>}
      </div>
      <PaginationBar page={page} pageSize={15} total={total} onPage={setPage} lang={lang} />
      <ResultPanel data={manifest} lang={lang} />
    </div>
  );
}

// 8. Evidence Integrity & Signed External Checkpoints
export function EvidenceIntegrityPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, notify } = ctx;
  const [evidenceId, setEvidenceId] = useState('');
  const [result, setResult] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function callApi(path: string, method = 'GET') {
    if (!evidenceId) return;
    setBusy(true);
    try {
      const res = await api.request(path, { method });
      setResult(res);
      notify(lang === 'ar' ? 'تمت العملية بنجاح' : 'Operation completed');
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'التحقق من سلامة الأدلة ونقاط التحقق الخارجية' : 'Evidence Integrity & Signed Checkpoints'}</h2>
      <p className="muted">
        {lang === 'ar'
          ? 'يقوم التحقق بفك التشفير ومقارنة SHA-256 الأصلي، والتحقق من سلسلة HMAC، ومطابقة نقاط التحقق الموقّعة خارجياً لكشف أي حذف أو تعديل.'
          : 'Verifies original-byte SHA-256 after AES-GCM decryption, validates every HMAC custody link, and checks signed external checkpoints for tail deletion.'}
      </p>
      <div className="form-grid">
        <label>{lang === 'ar' ? 'معرّف الدليل' : 'Evidence ID'}
          <input type="number" min="1" value={evidenceId} onChange={(e) => setEvidenceId(e.target.value)} />
        </label>
        <div className="button-row">
          <button disabled={busy || !evidenceId} onClick={() => void callApi(`/api/v1/evidence/${evidenceId}/verify`, 'POST')}>
            {lang === 'ar' ? 'فحص SHA-256 وسلسلة الحيازة' : 'Verify Integrity & Chain'}
          </button>
          <button className="secondary" disabled={busy || !evidenceId} onClick={() => void callApi(`/api/v1/evidence/${evidenceId}/checkpoint`, 'POST')}>
            {lang === 'ar' ? 'إنشاء نقطة تحقق موقّعة خارجياً' : 'Create Signed Checkpoint'}
          </button>
          <button className="secondary" disabled={busy || !evidenceId} onClick={() => void callApi(`/api/v1/evidence/${evidenceId}/checkpoints`, 'GET')}>
            {lang === 'ar' ? 'عرض نقاط التحقق' : 'List Checkpoints'}
          </button>
        </div>
      </div>
      <ResultPanel data={result} lang={lang} />
    </div>
  );
}

// 9. Chain of Custody
export function ChainOfCustodyPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, notify } = ctx;
  const [evidenceId, setEvidenceId] = useState('');
  const [custody, setCustody] = useState<{ verification?: Record<string, unknown>; events?: Array<Record<string, unknown>> } | null>(null);
  const [busy, setBusy] = useState(false);

  async function loadCustody() {
    if (!evidenceId) return;
    setBusy(true);
    try {
      const data = await api.request<typeof custody>(`/api/v1/evidence/${evidenceId}/custody`);
      setCustody(data);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }

  async function addEvent(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!evidenceId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      await api.request(`/api/v1/evidence/${evidenceId}/custody-events`, {
        method: 'POST',
        body: JSON.stringify({
          event_type: f.get('event_type'),
          description: f.get('description'),
          approval_reference: f.get('approval_reference') ?? '',
        }),
      });
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم تسجيل حدث سلسلة الحيازة' : 'Custody event appended');
      await loadCustody();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'سلسلة الحيازة الرقمية (Chain of Custody)' : 'Chain of Custody'}</h2>
      <div className="form-grid">
        <label>{lang === 'ar' ? 'معرّف الدليل' : 'Evidence ID'}
          <input type="number" min="1" value={evidenceId} onChange={(e) => setEvidenceId(e.target.value)} />
        </label>
        <button disabled={busy || !evidenceId} onClick={() => void loadCustody()}>
          {lang === 'ar' ? 'تحميل السلسلة' : 'Load Custody Chain'}
        </button>
      </div>

      <form className="form-grid" onSubmit={addEvent}>
        <label>{lang === 'ar' ? 'نوع الحدث' : 'Event Type'}
          <select name="event_type">
            <option>REVIEWED</option><option>TRANSFERRED</option><option>SEALED</option>
            <option>LEGAL_HOLD</option><option>RELEASED</option><option>EXPORTED</option>
          </select>
        </label>
        <label>{lang === 'ar' ? 'مرجع الاعتماد (إلزامي للختم/الحجز/النقل)' : 'Approval Reference'}<input name="approval_reference" /></label>
        <label className="wide">{lang === 'ar' ? 'وصف الحدث' : 'Description'}<input name="description" required minLength={5} /></label>
        <button disabled={busy || !evidenceId}>{lang === 'ar' ? 'إضافة حدث حيازة' : 'Append Custody Event'}</button>
      </form>

      {custody?.events && (
        <div className="table-wrap">
          <table>
            <thead><tr><th>#</th><th>{lang === 'ar' ? 'الحدث' : 'Event'}</th><th>{lang === 'ar' ? 'المنفّذ' : 'Actor'}</th><th>{lang === 'ar' ? 'الوصف' : 'Description'}</th><th>HMAC</th><th>{lang === 'ar' ? 'الوقت' : 'Timestamp'}</th></tr></thead>
            <tbody>
              {custody.events.map((ev) => (
                <tr key={String(ev.sequence)}>
                  <td>{String(ev.sequence)}</td>
                  <td><StatusBadge value={String(ev.event_type)} /></td>
                  <td>#{String(ev.actor_id)}</td>
                  <td>{String(ev.description)}</td>
                  <td dir="ltr"><code>{String(ev.event_hash).slice(0, 14)}…</code></td>
                  <td>{String(ev.created_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

// 10. Threat Analysis
export function ThreatAnalysisPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [findings, setFindings] = useState<Array<Record<string, unknown>>>([]);
  const [extraResult, setExtraResult] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    if (!selectedCaseId) { setFindings([]); return; }
    setBusy(true);
    try {
      const data = await api.request<Array<Record<string, unknown>>>(`/api/v1/cases/${selectedCaseId}/analysis`);
      setFindings(Array.isArray(data) ? data : []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, selectedCaseId, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onAnalyze(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const evIds = String(f.get('evidence_ids') ?? '').split(',').map((s) => Number(s.trim())).filter((n) => n > 0);
      const res = await api.request(`/api/v1/cases/${selectedCaseId}/analysis`, {
        method: 'POST', body: JSON.stringify({ text: f.get('text'), evidence_ids: evIds }),
      });
      setExtraResult(res);
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم إنشاء نتيجة تحليل أولية بانتظار المراجعة البشرية' : 'Advisory finding created (pending human review)');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  async function onReview(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const id = Number(f.get('finding_id'));
      const status = String(f.get('reviewer_status'));
      const body: Record<string, unknown> = { reviewer_status: status, notes: String(f.get('notes')) };
      if (status === 'CORRECTED') body.corrected_classification = String(f.get('corrected_classification'));
      const res = await api.request(`/api/v1/analysis/${id}/review`, { method: 'PATCH', body: JSON.stringify(body) });
      setExtraResult(res);
      notify(lang === 'ar' ? 'تم حفظ المراجعة البشرية' : 'Human review recorded');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'محرك استخبارات التهديدات (العربية واليمنية والإنجليزية)' : 'Threat Intelligence Engine (Arabic/Yemeni/English)'}</h2>
      <p className="warning">
        {lang === 'ar'
          ? 'نتائج المحرك مؤشرات استشارية فقط. النقد السياسي والعمل الصحفي والسخرية لا تُعد انتهاكات تلقائياً، ولا يتم استنتاج الهوية الحقيقية أو إدانة أي شخص.'
          : 'All findings are advisory triage indicators only. Lawful criticism, journalism, and satire are never treated as automatic violations, and real identity or guilt is never inferred.'}
      </p>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      <form className="form-grid" onSubmit={onAnalyze}>
        <label className="wide">{lang === 'ar' ? 'النص العام الموثق للتحليل' : 'Documented Public Text'}
          <textarea name="text" rows={4} required placeholder={lang === 'ar' ? 'أدخل النص العربي أو اليمني أو المختلط...' : 'Paste documented public text...'} />
        </label>
        <label>{lang === 'ar' ? 'معرّفات الأدلة المرتبطة (مفصولة بفاصلة)' : 'Linked Evidence IDs (comma-separated)'}<input name="evidence_ids" placeholder="1, 2" /></label>
        <div className="button-row">
          <button disabled={busy || !selectedCaseId}>{lang === 'ar' ? 'تشغيل التحليل الاستشاري' : 'Run Advisory Analysis'}</button>
          <button type="button" className="secondary" disabled={busy} onClick={() => void api.request('/api/v1/analysis/metrics').then(setExtraResult).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'مؤشرات FP/FN والاختلاف' : 'FP/FN & Disagreement Metrics'}
          </button>
          <button type="button" className="secondary" disabled={busy} onClick={() => void api.request('/api/v1/analysis/benchmark', { method: 'POST' }).then(setExtraResult).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'تشغيل المعيار الاصطناعي' : 'Run Synthetic Benchmark'}
          </button>
        </div>
      </form>

      <form className="form-grid" onSubmit={onReview}>
        <h3 className="wide">{lang === 'ar' ? 'المراجعة البشرية والتصحيح (فصل المهام)' : 'Human Review & Manual Correction'}</h3>
        <label>{lang === 'ar' ? 'معرّف النتيجة' : 'Finding ID'}<input name="finding_id" type="number" min="1" required /></label>
        <label>{lang === 'ar' ? 'قرار المراجع' : 'Decision'}
          <select name="reviewer_status"><option>CONFIRMED</option><option>CORRECTED</option><option>DISMISSED</option></select>
        </label>
        <label>{lang === 'ar' ? 'التصنيف المصحح (عند التصحيح)' : 'Corrected Classification'}
          <select name="corrected_classification">
            {['THREAT','IMPERSONATION','HARASSMENT','DEFAMATION_POTENTIAL','EXTORTION','FRAUD','PRIVATE_INFORMATION_EXPOSURE','MISINFORMATION_REVIEW','OTHER_POLICY_VIOLATION','NO_VIOLATION_ESTABLISHED','NEEDS_HUMAN_REVIEW'].map((c) => <option key={c}>{c}</option>)}
          </select>
        </label>
        <label>{lang === 'ar' ? 'ملاحظات المراجع' : 'Reviewer Notes'}<input name="notes" required minLength={5} /></label>
        <button disabled={busy}>{lang === 'ar' ? 'اعتماد المراجعة' : 'Submit Review'}</button>
      </form>

      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'التصنيف' : 'Classification'}</th><th>{lang === 'ar' ? 'الثقة' : 'Conf.'}</th><th>{lang === 'ar' ? 'اللغة' : 'Lang'}</th><th>{lang === 'ar' ? 'المراجعة' : 'Review'}</th><th>{lang === 'ar' ? 'التفسير' : 'Explanation'}</th></tr></thead>
          <tbody>
            {findings.map((x) => (
              <tr key={String(x.id)}>
                <td>#{String(x.id)}</td>
                <td><StatusBadge value={String(x.classification)} /></td>
                <td>{String(x.confidence)}%</td>
                <td>{String(x.language_detected ?? '—')}</td>
                <td><StatusBadge value={String(x.reviewer_status)} /></td>
                <td>{String(x.explanation)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ResultPanel data={extraResult} lang={lang} />
    </div>
  );
}

// 11. Impersonation Analysis
export function ImpersonationAnalysisPage({ ctx }: { ctx: PageContext }) {
  const { api, me, lang, notify } = ctx;
  const [accountId, setAccountId] = useState('');
  const [instId, setInstId] = useState(String(me.institution_id ?? '1'));
  const [officials, setOfficials] = useState<Array<Record<string, unknown>>>([]);
  const [result, setResult] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function loadOfficials() {
    if (!instId) return;
    setBusy(true);
    try {
      const data = await api.request<Array<Record<string, unknown>>>(`/api/v1/institutions/${instId}/official-accounts`);
      setOfficials(Array.isArray(data) ? data : []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }

  async function addOfficial(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      const res = await api.request(`/api/v1/institutions/${instId}/official-accounts`, {
        method: 'POST',
        body: JSON.stringify({
          platform: f.get('platform'), official_url: f.get('official_url'),
          public_id: f.get('public_id'), display_name: f.get('display_name') ?? '',
          verification_reference: f.get('verification_reference'),
        }),
      });
      setResult(res);
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم تسجيل الحساب الرسمي في السجل' : 'Official account registered');
      await loadOfficials();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'تحليل الانتحال وسجل الحسابات الرسمية' : 'Impersonation Analysis & Official Registry'}</h2>
      <p className="warning">
        {lang === 'ar'
          ? 'تطابق اسم العرض وحده مؤشر للمراجعة البشرية فقط ولا يثبت الانتحال أو هوية مالك الحساب.'
          : 'Display name similarity is only a human-review lead and never proves impersonation or real-world identity.'}
      </p>
      <div className="form-grid">
        <label>{lang === 'ar' ? 'معرّف الحساب المبلّغ عنه' : 'Reported Account ID'}
          <input type="number" min="1" value={accountId} onChange={(e) => setAccountId(e.target.value)} />
        </label>
        <button disabled={busy || !accountId} onClick={() => void api.request(`/api/v1/accounts/${accountId}/assess-impersonation`, { method: 'POST' }).then((r) => { setResult(r); notify(lang === 'ar' ? 'تم التقييم' : 'Assessed'); }).catch((e) => notify(e.message, true))}>
          {lang === 'ar' ? 'مقارنة بالسجل الرسمي' : 'Assess Against Official Registry'}
        </button>
      </div>

      <h3>{lang === 'ar' ? 'سجل الحسابات الرسمية للمؤسسة' : 'Institution Official Account Registry'}</h3>
      <div className="form-grid">
        <label>{lang === 'ar' ? 'معرّف المؤسسة' : 'Institution ID'}<input type="number" min="1" value={instId} onChange={(e) => setInstId(e.target.value)} /></label>
        <button className="secondary" disabled={busy || !instId} onClick={() => void loadOfficials()}>
          {lang === 'ar' ? 'عرض السجل الرسمي' : 'Load Official Registry'}
        </button>
      </div>
      <form className="form-grid" onSubmit={addOfficial}>
        <label>{lang === 'ar' ? 'المنصة' : 'Platform'}<input name="platform" required placeholder="X / FACEBOOK / INSTAGRAM" /></label>
        <label>{lang === 'ar' ? 'الرابط الرسمي' : 'Official URL'}<input name="official_url" type="url" required /></label>
        <label>{lang === 'ar' ? 'المعرّف العام الرسمي' : 'Official Public ID'}<input name="public_id" required /></label>
        <label>{lang === 'ar' ? 'اسم العرض الرسمي' : 'Official Display Name'}<input name="display_name" /></label>
        <label className="wide">{lang === 'ar' ? 'مرجع التحقق الداخلي' : 'Verification Reference'}<input name="verification_reference" required minLength={3} /></label>
        <button disabled={busy || !instId}>{lang === 'ar' ? 'إضافة حساب رسمي' : 'Register Official Account'}</button>
      </form>
      {officials.length > 0 && <ResultPanel data={officials} lang={lang} />}
      <ResultPanel data={result} lang={lang} />
    </div>
  );
}
