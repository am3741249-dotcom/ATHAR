import { useQuery } from '@tanstack/react-query';
import {
  FileBarChart2,
  FileUp,
  GraduationCap,
  LogOut,
  Mail,
  ShieldCheck,
  User,
} from 'lucide-react';
import { Link } from 'react-router-dom';
import {
  fetchCareerPaths,
  fetchMajors,
  fetchMyPlans,
  fetchMyPracticalEvidences,
  fetchMyReports,
  fetchUniversities,
} from '../../shared/api/catalog';
import { useAuth } from '../auth/AuthContext';

export function ProfilePage() {
  const { user, logout } = useAuth();
  const isStudent = user?.role === 'student';

  const universitiesQuery = useQuery({
    queryKey: ['universities'],
    queryFn: fetchUniversities,
    retry: false,
  });

  const majorsQuery = useQuery({
    queryKey: ['majors'],
    queryFn: fetchMajors,
    retry: false,
  });

  const careerPathsQuery = useQuery({
    queryKey: ['career-paths'],
    queryFn: fetchCareerPaths,
    retry: false,
  });

  const plansQuery = useQuery({
    queryKey: ['my-plans'],
    queryFn: fetchMyPlans,
    enabled: isStudent,
    retry: false,
  });

  const reportsQuery = useQuery({
    queryKey: ['my-reports'],
    queryFn: fetchMyReports,
    enabled: isStudent,
    retry: false,
  });

  const evidencesQuery = useQuery({
    queryKey: ['my-practical-evidences'],
    queryFn: fetchMyPracticalEvidences,
    enabled: isStudent,
    retry: false,
  });

  if (!user) return null;

  const universityName =
    universitiesQuery.data?.find((u) => u.id === user.profile?.university_id)?.name_ar ??
    (user.profile?.university_id ? 'جامعة مسجلة' : 'غير محددة بعد');

  const majorName =
    majorsQuery.data?.find((m) => m.id === user.profile?.major_id)?.name_ar ??
    (user.profile?.major_id ? 'تخصص مسجل' : 'غير محدد بعد');

  const careerName =
    careerPathsQuery.data?.find((cp) => cp.id === user.profile?.target_career_path_id)?.title_ar ??
    (user.profile?.target_career_path_id ? 'مسار مسجل' : 'غير محدد بعد');

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <section className="rounded-3xl border border-athar-gold/30 bg-gradient-to-bl from-athar-navy/90 via-athar-deep to-athar-black p-6 md:p-8 shadow-xl">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="flex h-14 w-14 items-center justify-center rounded-2xl border border-cyan-400/40 bg-cyan-500/10 text-cyan-300">
              <User className="h-7 w-7" />
            </div>
            <div>
              <h1 className="text-2xl font-bold text-white">{user.full_name}</h1>
              <p className="mt-1 flex items-center gap-1.5 text-xs text-athar-slate">
                <Mail className="h-3.5 w-3.5 text-cyan-300" />
                <span dir="ltr">{user.email}</span>
              </p>
            </div>
          </div>

          <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-950/60 px-3 py-1 text-xs text-emerald-300">
            <ShieldCheck className="h-3.5 w-3.5" />
            {user.role === 'admin' ? 'مدير النظام' : 'حساب طالب نشط'}
          </span>
        </div>

        {isStudent && (
          <div className="mt-6 grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
              <div className="text-xs text-athar-slate">الجامعة</div>
              <div className="mt-1 text-sm font-semibold text-white">{universityName}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
              <div className="text-xs text-athar-slate">التخصص الأكاديمي</div>
              <div className="mt-1 text-sm font-semibold text-white">{majorName}</div>
            </div>
            <div className="rounded-xl border border-slate-800 bg-athar-black/50 p-4">
              <div className="text-xs text-athar-slate">المسار المهني المستهدف</div>
              <div className="mt-1 text-sm font-semibold text-white">{careerName}</div>
            </div>
          </div>
        )}
      </section>

      {isStudent && (
        <section className="grid gap-4 sm:grid-cols-3">
          <Link
            to="/study-plan"
            className="rounded-2xl border border-slate-800 bg-athar-navy/70 p-5 transition hover:border-athar-gold/50"
          >
            <FileUp className="h-5 w-5 text-athar-gold" />
            <div className="mt-3 text-xs text-athar-slate">الخطط الدراسية المرفوعة</div>
            <div className="mt-1 text-2xl font-bold text-white">
              {plansQuery.isLoading ? '—' : (plansQuery.data?.length ?? 0)}
            </div>
          </Link>

          <Link
            to="/reports"
            className="rounded-2xl border border-slate-800 bg-athar-navy/70 p-5 transition hover:border-cyan-400/50"
          >
            <FileBarChart2 className="h-5 w-5 text-cyan-300" />
            <div className="mt-3 text-xs text-athar-slate">تقارير التحليل المحفوظة</div>
            <div className="mt-1 text-2xl font-bold text-white">
              {reportsQuery.isLoading ? '—' : (reportsQuery.data?.length ?? 0)}
            </div>
          </Link>

          <Link
            to="/majors"
            className="rounded-2xl border border-slate-800 bg-athar-navy/70 p-5 transition hover:border-emerald-400/50"
          >
            <GraduationCap className="h-5 w-5 text-emerald-300" />
            <div className="mt-3 text-xs text-athar-slate">الأدلة العملية المقدمة</div>
            <div className="mt-1 text-2xl font-bold text-white">
              {evidencesQuery.isLoading ? '—' : (evidencesQuery.data?.length ?? 0)}
            </div>
          </Link>
        </section>
      )}

      <section className="rounded-2xl border border-slate-800 bg-athar-navy/60 p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-bold text-white">إدارة الجلسة والأمان</h2>
          <p className="mt-1 text-xs text-athar-slate">
            يمكنك تسجيل الخروج من هذا المتصفح أو إبطال جميع الجلسات المفتوحة على الأجهزة الأخرى.
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <button
            type="button"
            onClick={() => logout(false)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-700 px-4 py-2 text-xs font-semibold text-slate-200 transition hover:border-athar-gold"
          >
            <LogOut className="h-4 w-4" />
            <span>تسجيل الخروج</span>
          </button>
          <button
            type="button"
            onClick={() => logout(true)}
            className="inline-flex items-center gap-1.5 rounded-xl border border-red-500/40 bg-red-950/40 px-4 py-2 text-xs font-semibold text-red-200 transition hover:bg-red-950/70"
          >
            <LogOut className="h-4 w-4" />
            <span>تسجيل الخروج من جميع الأجهزة</span>
          </button>
        </div>
      </section>
    </div>
  );
}
