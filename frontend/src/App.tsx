import { useQuery } from '@tanstack/react-query';
import { Compass, FileCheck2, ShieldCheck, Sparkles, UploadCloud } from 'lucide-react';
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router-dom';
import { Layout } from './app/Layout';
import { AdminDashboardPage } from './features/admin/AdminDashboardPage';
import { AIAssistantPage } from './features/ai-assistant/AIAssistantPage';
import { AuthProvider, useAuth } from './features/auth/AuthContext';
import { LoginPage, RegisterPage } from './features/auth/AuthPages';
import { CareerPathDetailPage, CareerPathsListPage } from './features/career-paths/CareerPathsPage';
import { DashboardPage } from './features/dashboard/DashboardPage';
import { CybersecurityMajorPage } from './features/majors/CybersecurityMajorPage';
import { MajorPage } from './features/majors/MajorPage';
import { MajorsPage } from './features/majors/MajorsPage';
import { PlanWorkspacePage } from './features/plan-upload/PlanWorkspacePage';
import { ProfilePage } from './features/profile/ProfilePage';
import { ReportDetailPage, ReportsListPage } from './features/reports/ReportsPage';
import { SearchPage } from './features/search/SearchPage';
import { apiFetch } from './shared/api/client';

function HomePage() {
  const { user } = useAuth();
  const { data: health } = useQuery({
    queryKey: ['health'],
    queryFn: () => apiFetch<{ status: string; database: string; sqlite_foreign_keys: boolean | null }>('/health'),
    retry: false,
  });

  return (
    <div className="space-y-10">
      <section className="relative overflow-hidden rounded-2xl border border-athar-gold/30 bg-gradient-to-bl from-athar-navy/90 via-athar-deep to-athar-black p-6 md:p-12 shadow-[0_0_50px_rgba(6,182,212,0.09)]">
        <div className="max-w-3xl space-y-5">
          <span className="inline-flex items-center gap-2 rounded-full bg-athar-gold/10 px-3 py-1 text-xs font-medium text-athar-gold">
            <Sparkles className="h-3.5 w-3.5" />
            منصة التحليل الأكاديمي والمهاري المدعوم بالأدلة
          </span>
          <h1 className="text-3xl md:text-5xl font-bold leading-snug text-white">
            اكتشف أثر خطتك الجامعية على <span className="text-athar-gold">جاهزيتك المهنية</span> بدقة موثقة
          </h1>
          <p className="text-sm md:text-base text-slate-300 leading-relaxed">
            استكشف التخصصات الأكاديمية والمسارات المهنية، راجع المقررات والمهارات المطلوبة، أو ارفع خطتك الدراسية بصيغة PDF لمقارنتها بالخطط المرجعية ومتطلبات سوق العمل مع فصل صريح بين التغطية النظرية، التغطية العملية في المنهج، والإتقان الفردي الموثق.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            {user && (
              <Link
                to="/dashboard"
                className="rounded-xl bg-gradient-to-l from-cyan-400 to-blue-400 px-5 py-3 text-sm font-bold text-athar-deep hover:brightness-110"
              >
                الانتقال إلى لوحة الطالب
              </Link>
            )}
            <Link
              to="/majors/information-technology"
              className="rounded-xl bg-athar-gold px-5 py-3 text-sm font-bold text-athar-black hover:bg-athar-goldSoft"
            >
              استعرض تخصص تقنية المعلومات
            </Link>
            <Link
              to="/majors"
              className="rounded-xl border border-cyan-400/50 bg-cyan-500/10 px-5 py-3 text-sm font-semibold text-cyan-200 hover:bg-cyan-500/20"
            >
              تصفح التخصصات والأمن السيبراني
            </Link>
            <Link
              to="/study-plan"
              className="rounded-xl border border-athar-gold/50 px-5 py-3 text-sm font-semibold text-athar-gold hover:bg-athar-gold/10"
            >
              ابدأ تحليل خطتك الدراسية
            </Link>
          </div>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-800 bg-athar-navy/50 p-5 space-y-2">
          <UploadCloud className="h-6 w-6 text-athar-gold" />
          <h2 className="font-bold text-white">استخراج موثق بالاقتباس</h2>
          <p className="text-xs text-slate-300 leading-relaxed">
            كل مقرر مستخرج من PDF مرتبط برقم الصفحة والنص الأصلي مع مراجعة واعتماد الطالب قبل التحليل.
          </p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-athar-navy/50 p-5 space-y-2">
          <FileCheck2 className="h-6 w-6 text-athar-gold" />
          <h2 className="font-bold text-white">محرك مقارنة حتمي وقابل للتفسير</h2>
          <p className="text-xs text-slate-300 leading-relaxed">
            احتساب دقيق للساعات الإجبارية والاختيارية والمجتازة، مع رفض إصدار نسب مضللة عند نقص البيانات.
          </p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-athar-navy/50 p-5 space-y-2">
          <Compass className="h-6 w-6 text-athar-gold" />
          <h2 className="font-bold text-white">فصل النظرية عن الإتقان الفردي</h2>
          <p className="text-xs text-slate-300 leading-relaxed">
            تمييز واضح بين التغطية النظرية، الساعات المعملية في المنهج، والإتقان الفردي المثبت بمشاريع موثقة.
          </p>
        </div>
      </section>

      {health && (
        <div className="flex items-center gap-2 text-xs text-athar-slate">
          <ShieldCheck className="h-4 w-4 text-emerald-400" />
          حالة النظام: متصل ({health.database}) — قيود التكامل المرجعي: {health.sqlite_foreign_keys ? 'مفعلة' : '—'}
        </div>
      )}
    </div>
  );
}

function RequireAuth({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="py-12 text-center text-athar-slate">جارٍ التحقق من الجلسة...</div>;
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />;
  return <>{children}</>;
}

function RequireRole({ role, children }: { role: 'student' | 'admin'; children: React.ReactNode }) {
  const { user, loading } = useAuth();
  const location = useLocation();
  if (loading) return <div className="py-12 text-center text-athar-slate">جارٍ التحقق من الجلسة...</div>;
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />;
  if (user.role !== role) return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
}

function NotFoundPage() {
  return (
    <div className="mx-auto max-w-lg rounded-2xl border border-athar-gold/30 bg-athar-navy/75 p-8 text-center space-y-4">
      <h1 className="text-2xl font-bold text-white">الصفحة غير موجودة</h1>
      <p className="text-sm text-slate-300">
        تعذر العثور على المسار المطلوب. يمكنك العودة إلى الصفحة الرئيسية لمتابعة استخدام المنصة.
      </p>
      <Link
        to="/"
        className="inline-block rounded-xl bg-athar-gold px-5 py-2.5 text-sm font-bold text-athar-black hover:bg-athar-goldSoft"
      >
        العودة إلى الرئيسية
      </Link>
    </div>
  );
}

export function AppRoutes() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/" element={<HomePage />} />
        <Route path="/index.html" element={<Navigate to="/" replace />} />
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route
          path="/dashboard"
          element={
            <RequireAuth>
              <DashboardPage />
            </RequireAuth>
          }
        />
        <Route path="/majors" element={<MajorsPage />} />
        <Route path="/majors/cybersecurity" element={<CybersecurityMajorPage />} />
        <Route path="/majors/:majorId" element={<MajorPage />} />
        <Route path="/career-paths" element={<CareerPathsListPage />} />
        <Route path="/career-paths/:slug" element={<CareerPathDetailPage />} />
        <Route path="/search" element={<SearchPage />} />
        <Route
          path="/study-plan"
          element={
            <RequireRole role="student">
              <PlanWorkspacePage />
            </RequireRole>
          }
        />
        <Route
          path="/ai-assistant"
          element={
            <RequireRole role="student">
              <AIAssistantPage />
            </RequireRole>
          }
        />
        <Route
          path="/plans"
          element={
            <RequireRole role="student">
              <PlanWorkspacePage />
            </RequireRole>
          }
        />
        <Route
          path="/reports"
          element={
            <RequireRole role="student">
              <ReportsListPage />
            </RequireRole>
          }
        />
        <Route
          path="/reports/:reportId"
          element={
            <RequireRole role="student">
              <ReportDetailPage />
            </RequireRole>
          }
        />
        <Route
          path="/profile"
          element={
            <RequireAuth>
              <ProfilePage />
            </RequireAuth>
          }
        />
        <Route
          path="/admin"
          element={
            <RequireRole role="admin">
              <AdminDashboardPage />
            </RequireRole>
          }
        />
        <Route path="*" element={<NotFoundPage />} />
      </Route>
    </Routes>
  );
}

export function App() {
  return (
    <AuthProvider>
      <BrowserRouter>
        <AppRoutes />
      </BrowserRouter>
    </AuthProvider>
  );
}

export default App;
