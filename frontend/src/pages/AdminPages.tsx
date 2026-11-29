import { useCallback, useEffect, useState } from 'react';
import type { FormEvent } from 'react';
import type { PageContext } from '../types';
import { CasePicker, ConfirmModal, LoadingBox, PaginationBar, ResultPanel, StatusBadge } from '../components/Common';
import { t } from '../i18n';

// 18. Institutions (ROOT_OWNER only)
export function InstitutionsPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, notify } = ctx;
  const [rows, setRows] = useState<Array<{ id: number; code: string; name: string; active: boolean; retention_days_default?: number }>>([]);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const data = await api.request<typeof rows>('/api/v1/institutions');
      setRows(Array.isArray(data) ? data : []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      await api.request('/api/v1/institutions', {
        method: 'POST',
        body: JSON.stringify({
          code: f.get('code'), name: f.get('name'),
          retention_days_default: Number(f.get('retention_days_default')) || 365,
        }),
      });
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم إنشاء المؤسسة' : 'Institution created');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'إدارة المؤسسات (عزل المستأجرين)' : 'Institutions Management (Tenant Isolation)'}</h2>
      <form className="form-grid" onSubmit={onCreate}>
        <label>{lang === 'ar' ? 'رمز المؤسسة' : 'Code'}<input name="code" required pattern="[A-Za-z0-9_-]+" /></label>
        <label>{lang === 'ar' ? 'اسم المؤسسة' : 'Institution Name'}<input name="name" required /></label>
        <label>{lang === 'ar' ? 'مدة الاحتفاظ الافتراضية (أيام)' : 'Default Retention (days)'}<input name="retention_days_default" type="number" defaultValue="365" min="30" /></label>
        <button disabled={busy}>{lang === 'ar' ? 'إنشاء مؤسسة' : 'Create Institution'}</button>
      </form>
      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'الرمز' : 'Code'}</th><th>{lang === 'ar' ? 'الاسم' : 'Name'}</th><th>{lang === 'ar' ? 'الحالة' : 'Active'}</th><th></th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td>#{r.id}</td><td>{r.code}</td><td>{r.name}</td>
                <td><StatusBadge value={r.active ? 'ACTIVE' : 'INACTIVE'} /></td>
                <td>
                  <button className="small secondary" onClick={() => void api.request(`/api/v1/institutions/${r.id}`, { method: 'PATCH', body: JSON.stringify({ active: !r.active }) }).then(() => { notify('Updated'); void load(); }).catch((e) => notify(e.message, true))}>
                    {r.active ? (lang === 'ar' ? 'تعطيل' : 'Deactivate') : (lang === 'ar' ? 'تفعيل' : 'Activate')}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

// 19. Users and Permissions
export function UsersPermissionsPage({ ctx }: { ctx: PageContext }) {
  const { api, me, lang, notify } = ctx;
  const [users, setUsers] = useState<Array<{ id: number; username: string; role: string; institution_id: number | null; active: boolean; mfa_enabled: boolean }>>([]);
  const [rolesMatrix, setRolesMatrix] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const data = await api.request<typeof users>('/api/v1/admin/users');
      setUsers(Array.isArray(data) ? data : []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, notify]);

  useEffect(() => { void load(); }, [load]);

  async function onCreate(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setBusy(true);
    try {
      const f = new FormData(e.currentTarget);
      await api.request('/api/v1/admin/users', {
        method: 'POST',
        body: JSON.stringify({
          institution_id: Number(f.get('institution_id')),
          username: f.get('username'), password: f.get('password'), role: f.get('role'),
        }),
      });
      e.currentTarget.reset();
      notify(lang === 'ar' ? 'تم إنشاء المستخدم' : 'User created');
      await load();
    } catch (err) { notify(err instanceof Error ? err.message : 'Error', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'المستخدمون والأدوار والصلاحيات (RBAC)' : 'Users, Roles & Permissions (RBAC)'}</h2>
      <form className="form-grid" onSubmit={onCreate}>
        <label>{lang === 'ar' ? 'رقم المؤسسة' : 'Institution ID'}<input name="institution_id" type="number" min="1" defaultValue={me.institution_id ?? 1} required /></label>
        <label>{lang === 'ar' ? 'اسم المستخدم' : 'Username'}<input name="username" required minLength={3} /></label>
        <label>{lang === 'ar' ? 'كلمة المرور (12 حرفاً+)' : 'Password (12+ chars)'}<input name="password" type="password" required minLength={12} /></label>
        <label>{lang === 'ar' ? 'الدور' : 'Role'}
          <select name="role">
            {['SECURITY_DIRECTOR','CASE_MANAGER','INVESTIGATOR','EVIDENCE_OFFICER','LEGAL_REVIEWER','PLATFORM_REPORT_OFFICER','AUDITOR','READ_ONLY'].map((r) => <option key={r}>{r}</option>)}
          </select>
        </label>
        <div className="button-row">
          <button disabled={busy}>{lang === 'ar' ? 'إنشاء مستخدم' : 'Create User'}</button>
          <button type="button" className="secondary" onClick={() => void api.request('/api/v1/admin/roles').then(setRolesMatrix).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'مصفوفة الأدوار والصلاحيات' : 'View Role Matrix'}
          </button>
        </div>
      </form>

      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'المستخدم' : 'Username'}</th><th>{lang === 'ar' ? 'الدور' : 'Role'}</th><th>{lang === 'ar' ? 'المؤسسة' : 'Inst.'}</th><th>MFA</th><th>{lang === 'ar' ? 'نشط' : 'Active'}</th><th></th></tr></thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id}>
                <td>#{u.id}</td><td>{u.username}</td><td><StatusBadge value={u.role} /></td>
                <td>{u.institution_id ?? 'GLOBAL'}</td>
                <td><StatusBadge value={u.mfa_enabled ? 'PASS' : 'PENDING'} /></td>
                <td><StatusBadge value={u.active ? 'ACTIVE' : 'INACTIVE'} /></td>
                <td className="button-row">
                  {u.role !== 'ROOT_OWNER' && u.id !== me.id && (
                    <>
                      <button className="small secondary" onClick={() => void api.request(`/api/v1/admin/users/${u.id}/active?active=${!u.active}`, { method: 'PATCH' }).then(() => { notify('Updated'); void load(); }).catch((e) => notify(e.message, true))}>
                        {u.active ? (lang === 'ar' ? 'إيقاف' : 'Disable') : (lang === 'ar' ? 'تفعيل' : 'Enable')}
                      </button>
                      <button className="small secondary" onClick={() => void api.request(`/api/v1/admin/users/${u.id}/permissions`).then(setRolesMatrix).catch((e) => notify(e.message, true))}>
                        {lang === 'ar' ? 'الصلاحيات' : 'Perms'}
                      </button>
                    </>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ResultPanel data={rolesMatrix} lang={lang} />
    </div>
  );
}

// 20. Root Owner & Account Security
export function RootSecurityPage({ ctx }: { ctx: PageContext }) {
  const { api, me, lang, notify } = ctx;
  const [sessions, setSessions] = useState<Array<Record<string, unknown>>>([]);
  const [result, setResult] = useState<unknown>(null);
  const [confirmRevokeAll, setConfirmRevokeAll] = useState(false);
  const [busy, setBusy] = useState(false);

  const loadSessions = useCallback(async () => {
    setBusy(true);
    try {
      const res = await api.request<{ items: Array<Record<string, unknown>> }>('/api/v1/auth/sessions');
      setSessions(res.items ?? []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, notify]);

  useEffect(() => { void loadSessions(); }, [loadSessions]);

  return (
    <div>
      <h2>{lang === 'ar' ? 'أمان Root Owner وإدارة الجلسات وMFA وSSO' : 'Root Owner Security, Sessions, MFA & SSO'}</h2>
      <div className="detail-card">
        <p><strong>{me.username}</strong> · <StatusBadge value={me.role} /> · MFA: {me.mfa_enabled ? 'ON' : 'OFF'} · {lang === 'ar' ? 'رموز الاسترداد المتبقية' : 'Recovery codes remaining'}: {me.backup_codes_remaining ?? 0} · WebAuthn: {me.webauthn_count ?? 0}</p>
        <div className="button-row">
          <button onClick={() => void api.request('/api/v1/auth/mfa/recovery-codes', { method: 'POST' }).then((r) => { setResult(r); notify(lang === 'ar' ? 'تم توليد 10 رموز استرداد جديدة' : '10 new recovery codes generated'); }).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'توليد رموز استرداد MFA' : 'Regenerate MFA Recovery Codes'}
          </button>
          <button className="secondary" onClick={() => void api.request('/api/v1/auth/webauthn/register/begin', { method: 'POST' }).then(setResult).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'بدء تسجيل مفتاح WebAuthn/FIDO2' : 'Begin WebAuthn Key Registration'}
          </button>
          <button className="secondary" onClick={() => setConfirmRevokeAll(true)}>
            {lang === 'ar' ? 'إلغاء جميع الجلسات' : 'Revoke All Sessions'}
          </button>
          {['ROOT_OWNER', 'SECURITY_DIRECTOR', 'AUDITOR'].includes(me.role) && (
            <button className="secondary" onClick={() => void api.request('/api/v1/auth/security-events').then(setResult).catch((e) => notify(e.message, true))}>
              {lang === 'ar' ? 'مراقبة محاولات الدخول والحسابات المقفلة' : 'Security Monitoring Events'}
            </button>
          )}
        </div>
      </div>

      <div className="form-grid">
        <form onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          void api.request('/api/v1/auth/reauthenticate', {
            method: 'POST',
            body: JSON.stringify({ password: f.get('password'), totp_code: String(f.get('totp_code') || '') || null }),
          }).then((r) => { setResult(r); notify(lang === 'ar' ? 'تمت إعادة المصادقة بنجاح' : 'Privileged reauthentication succeeded'); }).catch((err) => notify(err.message, true));
        }}>
          <h4>{lang === 'ar' ? 'إعادة المصادقة للعمليات الحساسة' : 'Privileged Reauthentication'}</h4>
          <label>{lang === 'ar' ? 'كلمة المرور' : 'Password'}<input name="password" type="password" required /></label>
          <label>{lang === 'ar' ? 'رمز TOTP' : 'TOTP Code'}<input name="totp_code" maxLength={6} /></label>
          <button disabled={busy}>{lang === 'ar' ? 'تأكيد الهوية' : 'Reauthenticate'}</button>
        </form>

        <form onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          void api.request('/api/v1/auth/change-password', {
            method: 'POST',
            body: JSON.stringify({
              current_password: f.get('current_password'),
              new_password: f.get('new_password'),
              totp_code: String(f.get('totp_code') || '') || null,
            }),
          }).then((r) => { setResult(r); notify(lang === 'ar' ? 'تم تغيير كلمة المرور وإلغاء الجلسات' : 'Password changed; sessions revoked'); }).catch((err) => notify(err.message, true));
        }}>
          <h4>{lang === 'ar' ? 'تغيير كلمة المرور' : 'Change Password'}</h4>
          <label>{lang === 'ar' ? 'كلمة المرور الحالية' : 'Current Password'}<input name="current_password" type="password" required /></label>
          <label>{lang === 'ar' ? 'كلمة المرور الجديدة (12+)' : 'New Password (12+)'}<input name="new_password" type="password" required minLength={12} /></label>
          <label>{lang === 'ar' ? 'رمز TOTP' : 'TOTP Code'}<input name="totp_code" maxLength={6} /></label>
          <button disabled={busy}>{lang === 'ar' ? 'تحديث كلمة المرور' : 'Change Password'}</button>
        </form>
      </div>

      {me.role === 'ROOT_OWNER' && (
        <form className="form-grid" onSubmit={(e) => {
          e.preventDefault();
          const f = new FormData(e.currentTarget);
          void api.request('/api/v1/admin/sso/providers', {
            method: 'POST',
            body: JSON.stringify({
              name: f.get('name'), protocol: f.get('protocol'), issuer_url: f.get('issuer_url') ?? '',
              client_id: f.get('client_id') ?? '', default_institution_id: Number(f.get('default_institution_id')) || null,
              default_role: f.get('default_role'), enabled: f.get('enabled') === 'true',
            }),
          }).then((r) => { setResult(r); notify(lang === 'ar' ? 'تم حفظ مزود SSO' : 'SSO provider saved'); }).catch((err) => notify(err.message, true));
        }}>
          <h3 className="wide">{lang === 'ar' ? 'إعداد الدخول الموحّد OIDC / SAML (لا يمنح Root Owner أبداً)' : 'Configure OIDC / SAML SSO (Never promotes to Root Owner)'}</h3>
          <label>{lang === 'ar' ? 'اسم المزود' : 'Provider Name'}<input name="name" required placeholder="corp-oidc" /></label>
          <label>{lang === 'ar' ? 'البروتوكول' : 'Protocol'}<select name="protocol"><option>OIDC</option><option>SAML</option></select></label>
          <label>{lang === 'ar' ? 'رابط المصدر (Issuer URL)' : 'Issuer URL'}<input name="issuer_url" /></label>
          <label>Client ID<input name="client_id" /></label>
          <label>{lang === 'ar' ? 'معرّف المؤسسة الافتراضية' : 'Default Institution ID'}<input name="default_institution_id" type="number" min="1" /></label>
          <label>{lang === 'ar' ? 'الدور الافتراضي' : 'Default Role'}<select name="default_role"><option>READ_ONLY</option><option>INVESTIGATOR</option><option>AUDITOR</option></select></label>
          <label>{lang === 'ar' ? 'الحالة' : 'Enabled'}<select name="enabled"><option value="true">Enabled</option><option value="false">Disabled</option></select></label>
          <button disabled={busy}>{lang === 'ar' ? 'حفظ مزود SSO' : 'Save SSO Provider'}</button>
        </form>
      )}

      <h3>{lang === 'ar' ? 'الجلسات النشطة والسابقة' : 'Sessions'}</h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>IP</th><th>MFA</th><th>{lang === 'ar' ? 'الحالة' : 'Status'}</th><th>{lang === 'ar' ? 'تنتهي في' : 'Expires'}</th><th></th></tr></thead>
          <tbody>
            {sessions.map((s) => (
              <tr key={String(s.id)}>
                <td>#{String(s.id)} {s.current ? '(current)' : ''}</td>
                <td>{String(s.ip_address || '—')}</td>
                <td>{s.mfa_verified ? 'YES' : 'NO'}</td>
                <td><StatusBadge value={s.revoked ? 'REVOKED' : 'ACTIVE'} /></td>
                <td>{String(s.expires_at)}</td>
                <td>{!s.revoked && <button className="small secondary" onClick={() => void api.request(`/api/v1/auth/sessions/${s.id}/revoke`, { method: 'POST' }).then(() => void loadSessions()).catch((e) => notify(e.message, true))}>{lang === 'ar' ? 'إنهاء' : 'Revoke'}</button>}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ResultPanel data={result} lang={lang} />
      <ConfirmModal
        open={confirmRevokeAll}
        title={lang === 'ar' ? 'تأكيد إلغاء جميع الجلسات' : 'Confirm Revoke All Sessions'}
        message={lang === 'ar' ? 'سيتم تسجيل خروجك من جميع الأجهزة فوراً.' : 'All active tokens and refresh tokens will be revoked immediately.'}
        onCancel={() => setConfirmRevokeAll(false)}
        onConfirm={() => {
          setConfirmRevokeAll(false);
          void api.request('/api/v1/auth/revoke-all', { method: 'POST' }).then((r) => { setResult(r); notify('All sessions revoked'); }).catch((e) => notify(e.message, true));
        }}
        lang={lang}
      />
    </div>
  );
}

// 21. Reports & Independent Verification
export function ReportsPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, cases, selectedCaseId, setSelectedCaseId, notify } = ctx;
  const [verifyText, setVerifyText] = useState('');
  const [result, setResult] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function doExport(format: 'json' | 'html' | 'pdf') {
    if (!selectedCaseId) return;
    setBusy(true);
    try {
      await api.download(`/api/v1/cases/${selectedCaseId}/report?format=${format}`, `case-${selectedCaseId}-report.${format}`);
      notify(lang === 'ar' ? `تم تصدير تقرير ${format.toUpperCase()}` : `Exported ${format.toUpperCase()} report`);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }

  async function verifyUploaded() {
    setBusy(true);
    try {
      const parsed = JSON.parse(verifyText);
      const res = await api.request('/api/v1/reports/verify-payload', { method: 'POST', body: JSON.stringify({ report: parsed }) });
      setResult(res);
    } catch (e) { notify(e instanceof Error ? e.message : 'Invalid JSON', true); }
    finally { setBusy(false); }
  }

  return (
    <div>
      <h2>{lang === 'ar' ? 'تقارير التحقيق والتحقق المستقل من البصمة' : 'Investigation Reports & Independent Verification'}</h2>
      <p className="muted">
        {lang === 'ar'
          ? 'بصمة SHA-256 تتحقق من سلامة محتوى التقرير التسلسلي فقط، ولا تثبت بمفردها الحجية القانونية.'
          : 'A report SHA-256 hash verifies canonical byte integrity only; it does not by itself establish legal authenticity.'}
      </p>
      <CasePicker cases={cases} selected={selectedCaseId} onChange={setSelectedCaseId} lang={lang} />
      <div className="button-row">
        <button disabled={busy || !selectedCaseId} onClick={() => void doExport('json')}>{lang === 'ar' ? 'تصدير JSON' : 'Export JSON'}</button>
        <button disabled={busy || !selectedCaseId} onClick={() => void doExport('html')}>{lang === 'ar' ? 'تصدير HTML' : 'Export HTML'}</button>
        <button disabled={busy || !selectedCaseId} onClick={() => void doExport('pdf')}>{lang === 'ar' ? 'تصدير PDF' : 'Export PDF'}</button>
        <button className="secondary" disabled={busy || !selectedCaseId} onClick={() => void api.request(`/api/v1/reports/verify?case_id=${selectedCaseId}`).then(setResult).catch((e) => notify(e.message, true))}>
          {lang === 'ar' ? 'التحقق من بصمة التقرير' : 'Verify Report SHA-256'}
        </button>
      </div>
      <div className="detail-card">
        <h4>{lang === 'ar' ? 'التحقق المستقل من ملف تقرير JSON' : 'Verify Downloaded JSON Report Payload'}</h4>
        <textarea rows={5} value={verifyText} onChange={(e) => setVerifyText(e.target.value)} placeholder='{"report_metadata": ..., "report_integrity_hash": "..."}' dir="ltr" />
        <button className="secondary" style={{ marginTop: 10 }} disabled={busy || !verifyText.trim()} onClick={() => void verifyUploaded()}>
          {lang === 'ar' ? 'فحص التطابق المستقل' : 'Verify Canonical Hash'}
        </button>
      </div>
      <ResultPanel data={result} lang={lang} />
    </div>
  );
}

// 22. Audit Logs
export function AuditLogsPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, notify } = ctx;
  const [rows, setRows] = useState<Array<Record<string, unknown>>>([]);
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [actionFilter, setActionFilter] = useState('');
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const params = new URLSearchParams({ page: String(page), page_size: '25' });
      if (actionFilter.trim()) params.set('action', actionFilter.trim());
      const res = await api.request<{ items: Array<Record<string, unknown>>; total: number }>(`/api/v1/audit-logs?${params.toString()}`);
      setRows(res.items ?? []);
      setTotal(res.total ?? 0);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, page, actionFilter, notify]);

  useEffect(() => { void load(); }, [load]);

  return (
    <div>
      <h2>{lang === 'ar' ? 'سجلات التدقيق الأمني' : 'Security Audit Logs'}</h2>
      <div className="filter-bar">
        <input placeholder={lang === 'ar' ? 'تصفية حسب الإجراء (مثال: EVIDENCE)' : 'Filter by action (e.g. EVIDENCE)'} value={actionFilter} onChange={(e) => { setPage(1); setActionFilter(e.target.value); }} />
        <button className="secondary" onClick={() => void load()}>{t(lang, 'refresh')}</button>
      </div>
      {busy && <LoadingBox lang={lang} />}
      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'الوقت' : 'Timestamp'}</th><th>{lang === 'ar' ? 'المنفّذ' : 'Actor'}</th><th>{lang === 'ar' ? 'الإجراء' : 'Action'}</th><th>{lang === 'ar' ? 'الكائن' : 'Object'}</th><th>{lang === 'ar' ? 'التفاصيل' : 'Details'}</th></tr></thead>
          <tbody>
            {rows.map((r) => (
              <tr key={String(r.id)}>
                <td>#{String(r.id)}</td><td>{String(r.created_at)}</td><td>#{String(r.actor_id)}</td>
                <td><StatusBadge value={String(r.action)} /></td><td>{String(r.object_type)} #{String(r.object_id)}</td>
                <td>{String(r.details || '—')}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <PaginationBar page={page} pageSize={25} total={total} onPage={setPage} lang={lang} />
    </div>
  );
}

// 23. System Configuration (ROOT_OWNER only)
export function SystemConfigPage({ ctx }: { ctx: PageContext }) {
  const { api, lang, notify } = ctx;
  const [cfg, setCfg] = useState<unknown>(null);
  const [backups, setBackups] = useState<Array<Record<string, unknown>>>([]);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setBusy(true);
    try {
      const [c, b] = await Promise.all([
        api.request('/api/v1/system/config'),
        api.request<{ items: Array<Record<string, unknown>> }>('/api/v1/system/backups'),
      ]);
      setCfg(c);
      setBackups(b.items ?? []);
    } catch (e) { notify(e instanceof Error ? e.message : 'Error', true); }
    finally { setBusy(false); }
  }, [api, notify]);

  useEffect(() => { void load(); }, [load]);

  return (
    <div>
      <h2>{lang === 'ar' ? 'إعدادات النظام والنسخ الاحتياطي وتكامل الوحدات' : 'System Configuration, Backups & Integrations'}</h2>
      <form className="form-grid" onSubmit={(e) => {
        e.preventDefault();
        const f = new FormData(e.currentTarget);
        void api.request('/api/v1/system/config', {
          method: 'PATCH',
          body: JSON.stringify({ key: f.get('key'), value: f.get('value'), description: f.get('description') ?? '' }),
        }).then(() => { notify(lang === 'ar' ? 'تم حفظ الإعداد' : 'Configuration updated'); void load(); }).catch((err) => notify(err.message, true));
      }}>
        <label>{lang === 'ar' ? 'مفتاح الإعداد' : 'Config Key'}<input name="key" required placeholder="DEFAULT_FOLLOWUP_INTERVAL_HOURS" /></label>
        <label>{lang === 'ar' ? 'القيمة' : 'Value'}<input name="value" required /></label>
        <label className="wide">{lang === 'ar' ? 'الوصف' : 'Description'}<input name="description" /></label>
        <div className="button-row">
          <button disabled={busy}>{lang === 'ar' ? 'حفظ الإعداد' : 'Save Config'}</button>
          <button type="button" className="secondary" disabled={busy} onClick={() => void api.request('/api/v1/system/backups', { method: 'POST', body: JSON.stringify({ notes: 'Manual Root Owner backup' }) }).then(() => { notify(lang === 'ar' ? 'تم إنشاء نسخة احتياطية' : 'Backup created'); void load(); }).catch((e) => notify(e.message, true))}>
            {lang === 'ar' ? 'إنشاء نسخة احتياطية الآن' : 'Create Database Backup'}
          </button>
        </div>
      </form>

      <h3>{lang === 'ar' ? 'سجل النسخ الاحتياطية' : 'Database Backups'}</h3>
      <div className="table-wrap">
        <table>
          <thead><tr><th>ID</th><th>{lang === 'ar' ? 'الملف' : 'Filename'}</th><th>{lang === 'ar' ? 'النوع' : 'Type'}</th><th>SHA-256</th><th></th></tr></thead>
          <tbody>
            {backups.map((b) => (
              <tr key={String(b.id)}>
                <td>#{String(b.id)}</td><td>{String(b.filename)}</td><td>{String(b.backup_type)}</td>
                <td dir="ltr"><code>{String(b.sha256).slice(0, 16)}…</code></td>
                <td><button className="small secondary" onClick={() => void api.request(`/api/v1/system/backups/${b.id}/verify`, { method: 'POST' }).then((r) => notify(`Verify: ${JSON.stringify(r)}`)).catch((e) => notify(e.message, true))}>{lang === 'ar' ? 'تحقق' : 'Verify'}</button></td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <ResultPanel data={cfg} lang={lang} />
    </div>
  );
}
