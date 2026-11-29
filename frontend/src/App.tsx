import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import type { CaseItem, Lang, Me, PageContext, PageId } from './types';
import { API_BASE, createApiClient } from './api';
import { canAccessPage, GROUP_LABELS, PAGE_TITLES, t } from './i18n';
import {
  AccountsPage, CaseDetailPage, CasesPage, CreateCasePage, DashboardPage, PublicPostsPage,
} from './pages/WorkspacePages';
import {
  ChainOfCustodyPage, EvidenceIntegrityPage, EvidenceVaultPage, ImpersonationAnalysisPage, ThreatAnalysisPage,
} from './pages/ForensicsPages';
import {
  AttributionRequestsPage, CorrelationPage, LegalEscalationsPage, PlatformReportsPage, PlatformResponsesPage, TimelinePage,
} from './pages/EnforcementPages';
import {
  AuditLogsPage, InstitutionsPage, ReportsPage, RootSecurityPage, SystemConfigPage, UsersPermissionsPage,
} from './pages/AdminPages';

const MFA_ROLES = new Set([
  'ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR',
  'LEGAL_REVIEWER', 'EVIDENCE_OFFICER', 'PLATFORM_REPORT_OFFICER', 'AUDITOR',
]);

const ALL_PAGES = Object.keys(PAGE_TITLES) as PageId[];
const GROUPS: Array<'workspace' | 'forensics' | 'enforcement' | 'admin'> = ['workspace', 'forensics', 'enforcement', 'admin'];

export default function App() {
  const [lang, setLang] = useState<Lang>('ar');
  const [accessToken, setAccessToken] = useState('');
  const [refreshToken, setRefreshToken] = useState('');
  const accessRef = useRef('');
  const refreshRef = useRef('');
  accessRef.current = accessToken;
  refreshRef.current = refreshToken;

  const [me, setMe] = useState<Me | null>(null);
  const [page, setPage] = useState<PageId>('dashboard');
  const [cases, setCases] = useState<CaseItem[]>([]);
  const [selectedCaseId, setSelectedCaseId] = useState<number | ''>('');
  const [notice, setNotice] = useState<{ text: string; isError: boolean } | null>(null);
  const [busy, setBusy] = useState(false);

  // Auth / MFA state
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [totp, setTotp] = useState('');
  const [recoveryCode, setRecoveryCode] = useState('');
  const [bootstrapToken, setBootstrapToken] = useState('');
  const [rootRecoveryToken, setRootRecoveryToken] = useState('');
  const [needsMfa, setNeedsMfa] = useState(false);
  const [mfaSecret, setMfaSecret] = useState('');
  const [mfaCode, setMfaCode] = useState('');
  const [recoveryCodesShown, setRecoveryCodesShown] = useState<string[]>([]);

  useEffect(() => {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
  }, [lang]);

  const notify = useCallback((text: string, isError = false) => {
    setNotice({ text, isError });
  }, []);

  const clearAuth = useCallback(() => {
    setAccessToken('');
    setRefreshToken('');
    setMe(null);
    setCases([]);
    setSelectedCaseId('');
    setNeedsMfa(false);
  }, []);

  const api = useMemo(
    () =>
      createApiClient(
        () => accessRef.current,
        () => refreshRef.current,
        (a, r) => {
          setAccessToken(a);
          setRefreshToken(r);
        },
        clearAuth,
      ),
    [clearAuth],
  );

  const refreshGlobal = useCallback(async () => {
    if (!accessRef.current) return;
    const who = await api.request<Me>('/api/v1/auth/me');
    setMe(who);
    if (MFA_ROLES.has(who.role) && !who.mfa_enabled) {
      setCases([]);
      return;
    }
    const list = await api.request<{ items: CaseItem[] }>('/api/v1/cases?page=1&page_size=50');
    const rows = list.items ?? [];
    setCases(rows);
    if (selectedCaseId === '' && rows.length) {
      setSelectedCaseId(rows[0].id);
    }
  }, [api, selectedCaseId]);

  useEffect(() => {
    if (accessToken) {
      void refreshGlobal().catch((e) => notify(e instanceof Error ? e.message : 'Error', true));
    }
  }, [accessToken, refreshGlobal, notify]);

  async function doLogin(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setNotice(null);
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          username,
          password,
          totp_code: totp.trim() || undefined,
          recovery_code: recoveryCode.trim() || undefined,
        }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail ?? 'Login failed');
      setAccessToken(body.access_token);
      setRefreshToken(body.refresh_token ?? '');
      setNeedsMfa(Boolean(body.mfa_setup_required));
      setTotp('');
      setRecoveryCode('');
      notify(body.mfa_setup_required
        ? (lang === 'ar' ? 'يلزم تفعيل المصادقة متعددة العوامل (MFA) قبل تنفيذ أي إجراء.' : 'MFA enrollment is required before accessing privileged operations.')
        : (lang === 'ar' ? 'تم تسجيل الدخول بنجاح.' : 'Signed in successfully.'));
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Login error', true);
    } finally {
      setBusy(false);
    }
  }

  async function doBootstrap(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/bootstrap-root`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ bootstrap_token: bootstrapToken, username, password }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail ?? 'Bootstrap failed');
      setBootstrapToken('');
      notify(lang === 'ar' ? 'تم إنشاء Root Owner الوحيد. سجّل الدخول ثم فعّل MFA.' : 'Exclusive Root Owner created. Sign in and enroll MFA.');
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Bootstrap error', true);
    } finally {
      setBusy(false);
    }
  }

  async function doRootRecovery(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await fetch(`${API_BASE}/api/v1/auth/root-recovery`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ recovery_token: rootRecoveryToken, username, new_password: password, reset_mfa: true }),
      });
      const body = await res.json();
      if (!res.ok) throw new Error(body.detail ?? 'Recovery failed');
      setRootRecoveryToken('');
      notify(lang === 'ar' ? 'تم تنفيذ استرداد Root Owner وإلغاء جميع الجلسات. سجّل الدخول وأعد تفعيل MFA.' : 'Root Owner recovery complete. Sign in and re-enroll MFA.');
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Recovery error', true);
    } finally {
      setBusy(false);
    }
  }

  async function doEnrollMfa() {
    setBusy(true);
    try {
      const r = await api.request<{ secret: string }>('/api/v1/auth/mfa/enroll', { method: 'POST' });
      setMfaSecret(r.secret);
    } catch (err) {
      notify(err instanceof Error ? err.message : 'MFA error', true);
    } finally {
      setBusy(false);
    }
  }

  async function doConfirmMfa(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const r = await api.request<{ recovery_codes?: string[] }>('/api/v1/auth/mfa/confirm', {
        method: 'POST',
        headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ code: mfaCode }),
      });
      setRecoveryCodesShown(r.recovery_codes ?? []);
      setNeedsMfa(false);
      notify(lang === 'ar' ? 'تم تفعيل MFA وتوليد رموز الاسترداد. احفظها ثم أعد تسجيل الدخول.' : 'MFA enabled. Save recovery codes offline, then sign in again.');
    } catch (err) {
      notify(err instanceof Error ? err.message : 'Confirm MFA error', true);
    } finally {
      setBusy(false);
    }
  }

  async function doLogout() {
    try {
      await api.request('/api/v1/auth/logout', { method: 'POST' });
    } catch { /* ignore */ }
    clearAuth();
  }

  const langToggle = (
    <button
      type="button"
      className="secondary small"
      onClick={() => setLang((prev) => (prev === 'ar' ? 'en' : 'ar'))}
    >
      {lang === 'ar' ? 'English (LTR)' : 'العربية (RTL)'}
    </button>
  );

  if (!accessToken || !me) {
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <div className="section-head">
            <p className="eyebrow">CYBER DEFENSE PLATFORM · SMTII v1.0-RC1</p>
            {langToggle}
          </div>
          <h1>{t(lang, 'appTitle')}</h1>
          <p className="muted">
            {lang === 'ar'
              ? 'الدخول مقصور على المحققين والمسؤولين المصرح لهم. لا يوجد تسجيل عام لـRoot Owner.'
              : 'Authorized personnel only. No public Root Owner registration.'}
          </p>
          <form onSubmit={doLogin}>
            <h2>{lang === 'ar' ? 'تسجيل الدخول' : 'Sign In'}</h2>
            <label>{lang === 'ar' ? 'اسم المستخدم' : 'Username'}<input value={username} onChange={(e) => setUsername(e.target.value)} required autoComplete="username" /></label>
            <label>{lang === 'ar' ? 'كلمة المرور' : 'Password'}<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} required autoComplete="current-password" /></label>
            <label>{lang === 'ar' ? 'رمز MFA (TOTP)' : 'MFA Code (TOTP)'}<input value={totp} onChange={(e) => setTotp(e.target.value)} inputMode="numeric" maxLength={6} /></label>
            <label>{lang === 'ar' ? 'أو رمز استرداد لمرة واحدة (اختياري)' : 'Or single-use Recovery Code (optional)'}<input value={recoveryCode} onChange={(e) => setRecoveryCode(e.target.value)} placeholder="XXXX-XXXX" /></label>
            <button disabled={busy}>{lang === 'ar' ? 'دخول' : 'Sign In'}</button>
          </form>

          <details>
            <summary>{lang === 'ar' ? 'التهيئة الأولية لمرة واحدة — إنشاء Root Owner' : 'One-Time Initial Bootstrap — Create Root Owner'}</summary>
            <form onSubmit={doBootstrap}>
              <label>Bootstrap Token<input value={bootstrapToken} onChange={(e) => setBootstrapToken(e.target.value)} required /></label>
              <label>{lang === 'ar' ? 'اسم Root Owner' : 'Root Owner Username'}<input value={username} onChange={(e) => setUsername(e.target.value)} required /></label>
              <label>{lang === 'ar' ? 'كلمة مرور قوية (12+ خانة)' : 'Strong Password (12+ chars)'}<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={12} required /></label>
              <button disabled={busy}>{lang === 'ar' ? 'إنشاء Root Owner الوحيد' : 'Bootstrap Exclusive Root Owner'}</button>
            </form>
          </details>

          <details>
            <summary>{lang === 'ar' ? 'إجراء الاسترداد الآمن لـRoot Owner' : 'Secure Root Owner Recovery Procedure'}</summary>
            <form onSubmit={doRootRecovery}>
              <label>Root Recovery Token<input value={rootRecoveryToken} onChange={(e) => setRootRecoveryToken(e.target.value)} required /></label>
              <label>{lang === 'ar' ? 'اسم Root Owner' : 'Root Owner Username'}<input value={username} onChange={(e) => setUsername(e.target.value)} required /></label>
              <label>{lang === 'ar' ? 'كلمة المرور الجديدة (12+ خانة)' : 'New Password (12+ chars)'}<input type="password" value={password} onChange={(e) => setPassword(e.target.value)} minLength={12} required /></label>
              <button className="secondary" disabled={busy}>{lang === 'ar' ? 'استرداد وتدوير كلمة المرور' : 'Recover & Rotate Credentials'}</button>
            </form>
          </details>

          {notice && <p className={notice.isError ? 'error-banner' : 'notice'}>{notice.text}</p>}
        </section>
      </main>
    );
  }

  if (needsMfa || (MFA_ROLES.has(me.role) && !me.mfa_enabled) || recoveryCodesShown.length > 0) {
    return (
      <main className="auth-shell">
        <section className="auth-card">
          <div className="section-head">
            <h1>{lang === 'ar' ? 'إعداد المصادقة متعددة العوامل (MFA)' : 'Multi-Factor Authentication Setup'}</h1>
            {langToggle}
          </div>
          {recoveryCodesShown.length > 0 ? (
            <>
              <p className="warning">
                {lang === 'ar'
                  ? 'احفظ رموز الاسترداد التالية في مكان آمن خارج النظام — لن تظهر مرة أخرى:'
                  : 'Save these single-use recovery codes securely offline — they will not be shown again:'}
              </p>
              <pre className="secret" dir="ltr">{recoveryCodesShown.join('\n')}</pre>
              <button onClick={() => { setRecoveryCodesShown([]); clearAuth(); }}>
                {lang === 'ar' ? 'حفظت الرموز — العودة لتسجيل الدخول' : 'I Saved the Codes — Return to Sign In'}
              </button>
            </>
          ) : (
            <>
              <p className="muted">
                {lang === 'ar'
                  ? 'يجب تفعيل TOTP MFA للحسابات ذات الصلاحيات قبل الوصول إلى القضايا والأدلة.'
                  : 'TOTP MFA is mandatory for privileged roles before accessing cases or evidence.'}
              </p>
              <button onClick={() => void doEnrollMfa()} disabled={busy}>
                {lang === 'ar' ? 'إنشاء سر TOTP' : 'Generate TOTP Secret'}
              </button>
              {mfaSecret && (
                <>
                  <label>{lang === 'ar' ? 'سر تطبيق المصادقة' : 'Authenticator Secret'}</label>
                  <code className="secret" dir="ltr">{mfaSecret}</code>
                  <code className="uri" dir="ltr">
                    otpauth://totp/Cyber%20Defense%20Platform:{encodeURIComponent(me.username)}?secret={mfaSecret}&amp;issuer=Cyber%20Defense%20Platform
                  </code>
                  <form onSubmit={doConfirmMfa}>
                    <label>{lang === 'ar' ? 'رمز التحقق (6 أرقام)' : '6-Digit Verification Code'}
                      <input value={mfaCode} onChange={(e) => setMfaCode(e.target.value)} minLength={6} maxLength={6} required />
                    </label>
                    <button disabled={busy}>{lang === 'ar' ? 'تأكيد وتفعيل MFA' : 'Confirm & Enable MFA'}</button>
                  </form>
                </>
              )}
            </>
          )}
          {notice && <p className={notice.isError ? 'error-banner' : 'notice'}>{notice.text}</p>}
        </section>
      </main>
    );
  }

  const ctx: PageContext = {
    api, me, lang, cases, selectedCaseId, setSelectedCaseId,
    navigate: (p) => { setPage(p); setNotice(null); },
    refreshGlobal, notify,
  };

  function renderPage() {
    switch (page) {
      case 'dashboard': return <DashboardPage ctx={ctx} />;
      case 'cases': return <CasesPage ctx={ctx} />;
      case 'create-case': return <CreateCasePage ctx={ctx} />;
      case 'case-detail': return <CaseDetailPage ctx={ctx} />;
      case 'accounts': return <AccountsPage ctx={ctx} />;
      case 'public-posts': return <PublicPostsPage ctx={ctx} />;
      case 'evidence-vault': return <EvidenceVaultPage ctx={ctx} />;
      case 'evidence-integrity': return <EvidenceIntegrityPage ctx={ctx} />;
      case 'chain-of-custody': return <ChainOfCustodyPage ctx={ctx} />;
      case 'threat-analysis': return <ThreatAnalysisPage ctx={ctx} />;
      case 'impersonation-analysis': return <ImpersonationAnalysisPage ctx={ctx} />;
      case 'platform-reports': return <PlatformReportsPage ctx={ctx} />;
      case 'platform-responses': return <PlatformResponsesPage ctx={ctx} />;
      case 'legal-escalations': return <LegalEscalationsPage ctx={ctx} />;
      case 'attribution-requests': return <AttributionRequestsPage ctx={ctx} />;
      case 'correlation': return <CorrelationPage ctx={ctx} />;
      case 'timeline': return <TimelinePage ctx={ctx} />;
      case 'institutions': return <InstitutionsPage ctx={ctx} />;
      case 'users-permissions': return <UsersPermissionsPage ctx={ctx} />;
      case 'root-security': return <RootSecurityPage ctx={ctx} />;
      case 'reports': return <ReportsPage ctx={ctx} />;
      case 'audit-logs': return <AuditLogsPage ctx={ctx} />;
      case 'system-config': return <SystemConfigPage ctx={ctx} />;
      default: return <DashboardPage ctx={ctx} />;
    }
  }

  return (
    <div className="app-layout">
      <aside className="sidebar" aria-label="Main navigation">
        <div className="brand">
          <p className="eyebrow">CDP · SMTII</p>
          <strong>v1.0-RC1</strong>
        </div>
        {GROUPS.map((grp) => {
          const grpPages = ALL_PAGES.filter((id) => PAGE_TITLES[id].group === grp && canAccessPage(me.role, id));
          if (!grpPages.length) return null;
          return (
            <div key={grp} className="nav-group">
              <div className="nav-group-title">{GROUP_LABELS[grp][lang]}</div>
              {grpPages.map((id) => (
                <button
                  key={id}
                  className={`nav-item ${page === id ? 'active' : ''}`}
                  onClick={() => ctx.navigate(id)}
                >
                  {PAGE_TITLES[id][lang]}
                </button>
              ))}
            </div>
          );
        })}
      </aside>

      <div className="main-col">
        <header className="topbar">
          <div>
            <h1>{t(lang, 'appTitle')}</h1>
            <p className="muted">{t(lang, 'appSubtitle')}</p>
          </div>
          <div className="user-block">
            <div><b>{me.username}</b> · <span className="state badge-info">{me.role}</span></div>
            <div className="button-row" style={{ margin: 0 }}>
              {langToggle}
              <button className="secondary small" onClick={() => void doLogout()}>{t(lang, 'logout')}</button>
            </div>
          </div>
        </header>

        {notice && (
          <div className={notice.isError ? 'error-banner' : 'notice'} role="status">
            {notice.text}
          </div>
        )}

        <main className="content">{renderPage()}</main>
        <footer>{t(lang, 'footerNotice')}</footer>
      </div>
    </div>
  );
}
