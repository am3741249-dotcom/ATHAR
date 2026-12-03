import { FormEvent, ReactNode, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import {
  CheckCircle2,
  Eye,
  EyeOff,
  KeyRound,
  Loader2,
  Lock,
  LogIn,
  Mail,
  ShieldCheck,
  Sparkles,
  User,
  UserPlus,
} from 'lucide-react';
import { ApiClientError } from '../../shared/api/client';
import { CyberBackdrop, CyberShieldGraphic } from '../../shared/components/CyberVisuals';
import { useAuth } from './AuthContext';

const EMAIL_REGEX = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

function getPasswordStrength(password: string): {
  level: 0 | 1 | 2 | 3;
  label: string;
  barClass: string;
  textClass: string;
} {
  if (!password) {
    return { level: 0, label: '', barClass: 'bg-slate-700', textClass: 'text-slate-400' };
  }
  let score = 0;
  if (password.length >= 8) score += 1;
  if (/[A-Za-z\u0600-\u06FF]/.test(password) && /\d/.test(password)) score += 1;
  if (password.length >= 12 || /[^A-Za-z0-9\s]/.test(password)) score += 1;

  if (score <= 1) {
    return {
      level: 1,
      label: 'ضعيفة',
      barClass: 'bg-amber-400 shadow-[0_0_8px_rgba(251,191,36,0.5)]',
      textClass: 'text-amber-300',
    };
  }
  if (score === 2) {
    return {
      level: 2,
      label: 'متوسطة',
      barClass: 'bg-cyan-400 shadow-[0_0_8px_rgba(34,211,238,0.6)]',
      textClass: 'text-cyan-300',
    };
  }
  return {
    level: 3,
    label: 'قوية',
    barClass: 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]',
    textClass: 'text-emerald-300',
  };
}

function AuthCyberShell({
  badge,
  title,
  subtitle,
  shieldLabel,
  children,
}: {
  badge: string;
  title: string;
  subtitle: string;
  shieldLabel: string;
  children: ReactNode;
}) {
  return (
    <section className="relative mx-auto max-w-5xl overflow-hidden rounded-3xl border border-cyan-500/25 bg-athar-deep/95 shadow-[0_0_60px_rgba(6,182,212,0.12)]">
      <CyberBackdrop variant="auth" />
      <div className="relative z-10 grid items-stretch lg:grid-cols-12">
        {/* Visual Security Showcase Panel */}
        <aside className="flex flex-col justify-between gap-6 border-b border-cyan-500/15 bg-gradient-to-b from-athar-navy/75 via-athar-deep/80 to-athar-black/90 p-6 md:p-8 lg:col-span-5 lg:border-b-0 lg:border-e">
          <div className="space-y-3">
            <span className="inline-flex items-center gap-2 rounded-full border border-cyan-400/30 bg-cyan-500/10 px-3 py-1 text-xs font-medium text-cyan-200">
              <Sparkles className="h-3.5 w-3.5 text-cyan-300" />
              {badge}
            </span>
            <h1 className="text-2xl font-bold leading-snug text-white">{title}</h1>
            <p className="text-xs md:text-sm leading-relaxed text-slate-300">{subtitle}</p>
          </div>

          <div className="py-2">
            <CyberShieldGraphic size="md" label={shieldLabel} />
          </div>

          <ul className="space-y-2.5 text-xs text-slate-300">
            <li className="flex items-center gap-2.5 rounded-xl border border-cyan-500/15 bg-athar-navy/50 px-3 py-2">
              <ShieldCheck className="h-4 w-4 shrink-0 text-cyan-300" />
              <span>تشفير كلمات المرور بمعيار Argon2 وحماية CSRF للجلسات</span>
            </li>
            <li className="flex items-center gap-2.5 rounded-xl border border-blue-500/15 bg-athar-navy/50 px-3 py-2">
              <KeyRound className="h-4 w-4 shrink-0 text-blue-300" />
              <span>تحليل أكاديمي ومهاري موثق بالأدلة دون بيانات مختلقة</span>
            </li>
          </ul>
        </aside>

        {/* Form Container */}
        <div className="flex items-center p-5 sm:p-8 md:p-10 lg:col-span-7">
          <div className="cyber-glass w-full rounded-2xl border border-cyan-500/20 p-6 sm:p-8 shadow-2xl">
            {children}
          </div>
        </div>
      </div>
    </section>
  );
}

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const intendedFrom = (location.state as { from?: { pathname?: string; search?: string } } | null)
    ?.from;

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    const normalizedEmail = email.trim();
    if (!EMAIL_REGEX.test(normalizedEmail)) {
      setError('يرجى إدخال بريد إلكتروني صحيح.');
      return;
    }
    if (!password) {
      setError('يرجى إدخال كلمة المرور.');
      return;
    }

    setSubmitting(true);
    try {
      const u = await login(normalizedEmail, password);
      setSuccess('تم التحقق من الجلسة بنجاح، جارٍ توجيهك إلى مساحتك...');
      const fromPath = intendedFrom?.pathname;
      const canUseIntended =
        typeof fromPath === 'string' &&
        fromPath.startsWith('/') &&
        fromPath !== '/login' &&
        fromPath !== '/register' &&
        (u.role === 'admin' || !fromPath.startsWith('/admin'));

      const target = canUseIntended
        ? `${fromPath}${intendedFrom?.search || ''}`
        : u.role === 'admin'
          ? '/admin'
          : '/dashboard';
      navigate(target, { replace: true });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'تعذر تسجيل الدخول.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCyberShell
      badge="بوابة الوصول الآمن — ATHAR"
      title="مرحبًا بعودتك إلى منصة التحليل الأكاديمي"
      subtitle="سجّل دخولك للوصول إلى خططك الدراسية، تقارير الفجوات المهارية، ومعايير الإتقان العملي الموثقة."
      shieldLabel="اتصال محمي ومصادقة موثقة"
    >
      <div className="mb-6 flex items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 text-cyan-300">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-400/35 bg-cyan-500/10">
            <LogIn className="h-5 w-5" />
          </div>
          <div>
            <h2 className="text-xl font-bold text-white">تسجيل الدخول</h2>
            <p className="text-xs text-athar-slate">أدخل بيانات حسابك للمتابعة</p>
          </div>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mb-4 rounded-xl border border-red-500/40 bg-red-950/60 px-4 py-3 text-sm text-red-200"
        >
          {error}
        </div>
      )}

      {success && (
        <div
          role="status"
          className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-950/50 px-4 py-3 text-sm text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>{success}</span>
        </div>
      )}

      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <div>
          <label htmlFor="login-email" className="mb-1.5 block text-sm font-medium text-slate-200">
            البريد الإلكتروني
          </label>
          <div className="relative">
            <Mail className="pointer-events-none absolute start-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-cyan-400/75" />
            <input
              id="login-email"
              type="email"
              required
              autoComplete="email"
              dir="ltr"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-xl border border-slate-700/80 bg-athar-black/80 py-2.5 pe-4 ps-10 text-sm text-white placeholder:text-slate-500 transition focus:border-cyan-400 focus:outline-none focus:ring-2 focus:ring-cyan-400/20"
              placeholder="name@example.com"
            />
          </div>
        </div>

        <div>
          <label htmlFor="login-password" className="mb-1.5 block text-sm font-medium text-slate-200">
            كلمة المرور
          </label>
          <div className="relative">
            <Lock className="pointer-events-none absolute start-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-cyan-400/75" />
            <input
              id="login-password"
              type={showPassword ? 'text' : 'password'}
              required
              autoComplete="current-password"
              dir="ltr"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-700/80 bg-athar-black/80 py-2.5 pe-11 ps-10 text-sm text-white placeholder:text-slate-500 transition focus:border-cyan-400 focus:outline-none focus:ring-2 focus:ring-cyan-400/20"
              placeholder="••••••••"
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? 'إخفاء كلمة المرور' : 'إظهار كلمة المرور'}
              aria-pressed={showPassword}
              className="absolute end-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-400 transition hover:bg-cyan-500/10 hover:text-cyan-300"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-l from-cyan-400 via-cyan-300 to-blue-400 px-4 py-3 text-sm font-bold text-athar-deep shadow-[0_0_24px_rgba(34,211,238,0.3)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>جارٍ الدخول...</span>
            </>
          ) : (
            <span>دخول</span>
          )}
        </button>
      </form>

      <div className="mt-6 border-t border-slate-800/80 pt-4 text-center text-xs text-athar-slate">
        طالب جديد؟{' '}
        <Link to="/register" className="font-semibold text-cyan-300 hover:text-cyan-200 hover:underline">
          إنشاء حساب طالب
        </Link>
      </div>
    </AuthCyberShell>
  );
}

export function RegisterPage() {
  const { registerStudent, login } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const strength = getPasswordStrength(password);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSuccess(null);

    const normalizedName = fullName.trim();
    const normalizedEmail = email.trim();

    if (normalizedName.length < 2) {
      setError('يرجى إدخال الاسم الكامل (حرفين على الأقل).');
      return;
    }
    if (!EMAIL_REGEX.test(normalizedEmail)) {
      setError('يرجى إدخال بريد إلكتروني صحيح.');
      return;
    }
    if (password.length < 8) {
      setError('كلمة المرور يجب أن تتكون من 8 أحرف على الأقل.');
      return;
    }
    if (password !== confirmPassword) {
      setError('تأكيد كلمة المرور غير مطابق لكلمة المرور.');
      return;
    }

    setSubmitting(true);
    try {
      await registerStudent({ email: normalizedEmail, password, full_name: normalizedName });
      await login(normalizedEmail, password);
      setSuccess('تم إنشاء الحساب وتسجيل الدخول بنجاح، جارٍ التوجيه...');
      navigate('/dashboard', { replace: true });
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'تعذر إنشاء الحساب.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthCyberShell
      badge="تسجيل طالب جديد — ATHAR"
      title="ابدأ رحلة تحليل خطتك الدراسية بدقة موثقة"
      subtitle="أنشئ حسابك الأكاديمي لرفع خطتك بصيغة PDF ومقارنتها بمتطلبات التخصص وسوق العمل في مسارات التقنية والأمن السيبراني."
      shieldLabel="حساب محمي وتشفير Argon2"
    >
      <div className="mb-6 flex items-center gap-2.5">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-cyan-400/35 bg-cyan-500/10 text-cyan-300">
          <UserPlus className="h-5 w-5" />
        </div>
        <div>
          <h2 className="text-xl font-bold text-white">إنشاء حساب طالب</h2>
          <p className="text-xs text-athar-slate">أدخل اسمك وبريدك وكلمة المرور لإنشاء الحساب</p>
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="mb-4 rounded-xl border border-red-500/40 bg-red-950/60 px-4 py-3 text-sm text-red-200"
        >
          {error}
        </div>
      )}

      {success && (
        <div
          role="status"
          className="mb-4 flex items-center gap-2 rounded-xl border border-emerald-500/40 bg-emerald-950/50 px-4 py-3 text-sm text-emerald-200"
        >
          <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
          <span>{success}</span>
        </div>
      )}

      <form onSubmit={onSubmit} noValidate className="space-y-4">
        <div>
          <label htmlFor="register-full-name" className="mb-1.5 block text-sm font-medium text-slate-200">
            الاسم الكامل
          </label>
          <div className="relative">
            <User className="pointer-events-none absolute start-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-cyan-400/75" />
            <input
              id="register-full-name"
              type="text"
              required
              minLength={2}
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full rounded-xl border border-slate-700/80 bg-athar-black/80 py-2.5 pe-4 ps-10 text-sm text-white placeholder:text-slate-500 transition focus:border-cyan-400 focus:outline-none focus:ring-2 focus:ring-cyan-400/20"
              placeholder="مثال: سارة أحمد"
            />
          </div>
        </div>

        <div>
          <label htmlFor="register-email" className="mb-1.5 block text-sm font-medium text-slate-200">
            البريد الإلكتروني
          </label>
          <div className="relative">
            <Mail className="pointer-events-none absolute start-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-cyan-400/75" />
            <input
              id="register-email"
              type="email"
              required
              autoComplete="email"
              dir="ltr"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-xl border border-slate-700/80 bg-athar-black/80 py-2.5 pe-4 ps-10 text-sm text-white placeholder:text-slate-500 transition focus:border-cyan-400 focus:outline-none focus:ring-2 focus:ring-cyan-400/20"
              placeholder="student@university.edu"
            />
          </div>
        </div>

        <div>
          <label htmlFor="register-password" className="mb-1.5 block text-sm font-medium text-slate-200">
            كلمة المرور (8 أحرف على الأقل)
          </label>
          <div className="relative">
            <Lock className="pointer-events-none absolute start-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-cyan-400/75" />
            <input
              id="register-password"
              type={showPassword ? 'text' : 'password'}
              required
              minLength={8}
              autoComplete="new-password"
              dir="ltr"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-700/80 bg-athar-black/80 py-2.5 pe-11 ps-10 text-sm text-white placeholder:text-slate-500 transition focus:border-cyan-400 focus:outline-none focus:ring-2 focus:ring-cyan-400/20"
              placeholder="••••••••"
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? 'إخفاء كلمة المرور' : 'إظهار كلمة المرور'}
              aria-pressed={showPassword}
              className="absolute end-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-400 transition hover:bg-cyan-500/10 hover:text-cyan-300"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
          {strength.level > 0 && (
            <div className="mt-2 flex items-center gap-2 text-[11px]">
              <div className="flex flex-1 gap-1.5">
                {[1, 2, 3].map((step) => (
                  <span
                    key={step}
                    className={`h-1.5 flex-1 rounded-full transition ${
                      strength.level >= step ? strength.barClass : 'bg-slate-800'
                    }`}
                  />
                ))}
              </div>
              <span className={strength.textClass}>القوة: {strength.label}</span>
            </div>
          )}
        </div>

        <div>
          <label
            htmlFor="register-confirm-password"
            className="mb-1.5 block text-sm font-medium text-slate-200"
          >
            تأكيد كلمة المرور
          </label>
          <div className="relative">
            <Lock className="pointer-events-none absolute start-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-cyan-400/75" />
            <input
              id="register-confirm-password"
              type={showConfirmPassword ? 'text' : 'password'}
              required
              minLength={8}
              autoComplete="new-password"
              dir="ltr"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              className="w-full rounded-xl border border-slate-700/80 bg-athar-black/80 py-2.5 pe-11 ps-10 text-sm text-white placeholder:text-slate-500 transition focus:border-cyan-400 focus:outline-none focus:ring-2 focus:ring-cyan-400/20"
              placeholder="••••••••"
            />
            <button
              type="button"
              onClick={() => setShowConfirmPassword((prev) => !prev)}
              aria-label={showConfirmPassword ? 'إخفاء تأكيد كلمة المرور' : 'إظهار تأكيد كلمة المرور'}
              aria-pressed={showConfirmPassword}
              className="absolute end-2.5 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-400 transition hover:bg-cyan-500/10 hover:text-cyan-300"
            >
              {showConfirmPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          </div>
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-l from-cyan-400 via-cyan-300 to-blue-400 px-4 py-3 text-sm font-bold text-athar-deep shadow-[0_0_24px_rgba(34,211,238,0.3)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-60"
        >
          {submitting ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>جارٍ الإنشاء...</span>
            </>
          ) : (
            <span>إنشاء الحساب</span>
          )}
        </button>
      </form>

      <div className="mt-6 border-t border-slate-800/80 pt-4 text-center text-xs text-athar-slate">
        لديك حساب مسبقًا؟{' '}
        <Link to="/login" className="font-semibold text-cyan-300 hover:text-cyan-200 hover:underline">
          تسجيل الدخول
        </Link>
      </div>
    </AuthCyberShell>
  );
}
