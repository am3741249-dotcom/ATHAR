import { FormEvent, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { LogIn, UserPlus } from 'lucide-react';
import { ApiClientError } from '../../shared/api/client';
import { useAuth } from './AuthContext';

export function LoginPage() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const u = await login(email.trim(), password);
      navigate(u.role === 'admin' ? '/admin' : '/plans');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'تعذر تسجيل الدخول.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-md rounded-2xl border border-athar-gold/30 bg-athar-navy/80 p-6 md:p-8 shadow-xl">
      <div className="flex items-center gap-2 text-athar-gold mb-4">
        <LogIn className="h-5 w-5" />
        <h2 className="text-xl font-bold">تسجيل الدخول</h2>
      </div>
      {error && (
        <div className="mb-4 rounded-lg border border-red-500/40 bg-red-950/50 p-3 text-sm text-red-200">
          {error}
        </div>
      )}
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <label htmlFor="login-email" className="block text-sm text-slate-300 mb-1">البريد الإلكتروني</label>
          <input
            id="login-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-sm text-white focus:border-athar-gold focus:outline-none"
            placeholder="name@example.com"
          />
        </div>
        <div>
          <label htmlFor="login-password" className="block text-sm text-slate-300 mb-1">كلمة المرور</label>
          <input
            id="login-password"
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-sm text-white focus:border-athar-gold focus:outline-none"
          />
        </div>
        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg bg-athar-gold px-4 py-2.5 text-sm font-bold text-athar-black hover:bg-athar-goldSoft disabled:opacity-60"
        >
          {submitting ? 'جارٍ الدخول...' : 'دخول'}
        </button>
      </form>
      <p className="mt-4 text-center text-xs text-athar-slate">
        طالب جديد؟{' '}
        <Link to="/register" className="text-athar-gold hover:underline">
          إنشاء حساب طالب
        </Link>
      </p>
    </div>
  );
}

export function RegisterPage() {
  const { registerStudent, login } = useAuth();
  const navigate = useNavigate();
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const normalizedEmail = email.trim();
      const normalizedName = fullName.trim();
      await registerStudent({ email: normalizedEmail, password, full_name: normalizedName });
      await login(normalizedEmail, password);
      navigate('/plans');
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : 'تعذر إنشاء الحساب.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="mx-auto max-w-md rounded-2xl border border-athar-gold/30 bg-athar-navy/80 p-6 md:p-8 shadow-xl">
      <div className="flex items-center gap-2 text-athar-gold mb-4">
        <UserPlus className="h-5 w-5" />
        <h2 className="text-xl font-bold">إنشاء حساب طالب</h2>
      </div>
      {error && (
        <div className="mb-4 rounded-lg border border-red-500/40 bg-red-950/50 p-3 text-sm text-red-200">
          {error}
        </div>
      )}
      <form onSubmit={onSubmit} className="space-y-4">
        <div>
          <label htmlFor="register-full-name" className="block text-sm text-slate-300 mb-1">الاسم الكامل</label>
          <input
            id="register-full-name"
            type="text"
            required
            minLength={2}
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-sm text-white focus:border-athar-gold focus:outline-none"
          />
        </div>
        <div>
          <label htmlFor="register-email" className="block text-sm text-slate-300 mb-1">البريد الإلكتروني</label>
          <input
            id="register-email"
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-sm text-white focus:border-athar-gold focus:outline-none"
          />
        </div>
        <div>
          <label htmlFor="register-password" className="block text-sm text-slate-300 mb-1">كلمة المرور (8 أحرف على الأقل)</label>
          <input
            id="register-password"
            type="password"
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-athar-black px-3 py-2 text-sm text-white focus:border-athar-gold focus:outline-none"
          />
        </div>
        <button
          type="submit"
          disabled={submitting}
          className="w-full rounded-lg bg-athar-gold px-4 py-2.5 text-sm font-bold text-athar-black hover:bg-athar-goldSoft disabled:opacity-60"
        >
          {submitting ? 'جارٍ الإنشاء...' : 'إنشاء الحساب'}
        </button>
      </form>
      <p className="mt-4 text-center text-xs text-athar-slate">
        لديك حساب مسبقًا؟{' '}
        <Link to="/login" className="text-athar-gold hover:underline">
          تسجيل الدخول
        </Link>
      </p>
    </div>
  );
}
