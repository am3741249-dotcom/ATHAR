import { Menu, Search, X, LogOut, User } from 'lucide-react';
import { FormEvent, useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../features/auth/AuthContext';

export function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [searchQ, setSearchQ] = useState('');
  const [menuOpen, setMenuOpen] = useState(false);

  function onSearch(e: FormEvent) {
    e.preventDefault();
    if (searchQ.trim()) {
      navigate(`/search?q=${encodeURIComponent(searchQ.trim())}`);
      setMenuOpen(false);
    }
  }

  const navClass = ({ isActive }: { isActive: boolean }) =>
    `text-sm transition px-2.5 py-1.5 rounded-lg whitespace-nowrap ${
      isActive ? 'text-athar-gold font-bold bg-athar-gold/10' : 'text-slate-300 hover:text-athar-gold'
    }`;

  const homePath = user ? '/dashboard' : '/';

  return (
    <div className="min-h-screen flex flex-col bg-gradient-to-b from-athar-black via-athar-navy to-athar-black text-slate-100">
      <header className="sticky top-0 z-30 border-b border-athar-gold/25 bg-athar-black/90 backdrop-blur">
        <div className="mx-auto max-w-7xl px-4 py-3 flex items-center justify-between gap-4">
          <Link to={homePath} className="flex items-center gap-2.5 shrink-0">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-athar-gold/60 bg-athar-navyLight text-athar-gold font-bold text-sm">
              أثَر
            </div>
            <div>
              <div className="text-base font-bold text-athar-gold leading-tight">ATHAR | أثَر</div>
              <div className="text-[11px] text-athar-slate hidden sm:block">منصة التحليل الأكاديمي والمهاري</div>
            </div>
          </Link>

          <form onSubmit={onSearch} className="hidden md:flex flex-1 max-w-sm items-center relative">
            <input
              type="search"
              value={searchQ}
              onChange={(e) => setSearchQ(e.target.value)}
              placeholder="ابحث عن تخصص، مقرر، مهارة، مسار..."
              aria-label="البحث الشامل"
              className="w-full rounded-xl border border-slate-700 bg-athar-navy/90 pe-10 ps-3 py-1.5 text-xs text-white focus:border-athar-gold focus:outline-none"
            />
            <button
              type="submit"
              aria-label="تنفيذ البحث"
              className="absolute end-2.5 text-athar-gold hover:text-athar-goldSoft"
            >
              <Search className="h-4 w-4" />
            </button>
          </form>

          <nav aria-label="التنقل الرئيسي" className="hidden lg:flex items-center gap-1.5">
            <NavLink to={homePath} end className={navClass}>
              الرئيسية
            </NavLink>
            <NavLink to="/majors" className={navClass}>
              التخصصات
            </NavLink>
            <NavLink to="/career-paths" className={navClass}>
              المسارات المهنية
            </NavLink>
            {user?.role === 'student' && (
              <>
                <NavLink to="/study-plan" className={navClass}>
                  خطتي الدراسية
                </NavLink>
                <NavLink to="/ai-assistant" className={navClass}>
                  اسأل أثَر AI
                </NavLink>
                <NavLink to="/reports" className={navClass}>
                  تقاريري
                </NavLink>
              </>
            )}
            {user?.role === 'admin' && (
              <NavLink to="/admin" className={navClass}>
                لوحة الإدارة
              </NavLink>
            )}
            {user && (
              <NavLink to="/profile" className={navClass}>
                حسابي
              </NavLink>
            )}
          </nav>

          <div className="hidden lg:flex items-center gap-2 shrink-0">
            {user ? (
              <>
                <Link
                  to="/profile"
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-athar-navy/70 px-2.5 py-1.5 text-xs text-athar-goldSoft hover:border-athar-gold/50"
                >
                  <User className="h-3.5 w-3.5" />
                  <span>{user.full_name}</span>
                </Link>
                <button
                  type="button"
                  onClick={() => logout()}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300 hover:border-athar-gold"
                >
                  <LogOut className="h-3.5 w-3.5" /> خروج
                </button>
              </>
            ) : (
              <>
                <Link
                  to="/login"
                  className="rounded-lg border border-athar-gold/50 px-3 py-1.5 text-xs font-medium text-athar-gold hover:bg-athar-gold/10"
                >
                  دخول
                </Link>
                <Link
                  to="/register"
                  className="rounded-lg bg-athar-gold px-3 py-1.5 text-xs font-bold text-athar-black hover:bg-athar-goldSoft"
                >
                  حساب طالب
                </Link>
              </>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMenuOpen((v) => !v)}
            className="lg:hidden rounded-lg border border-slate-700 p-2 text-athar-gold"
            aria-label="القائمة"
            aria-expanded={menuOpen}
          >
            {menuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {menuOpen && (
          <div className="lg:hidden border-t border-slate-800 bg-athar-black px-4 py-4 space-y-3">
            <form onSubmit={onSearch} className="flex gap-2">
              <input
                type="search"
                value={searchQ}
                onChange={(e) => setSearchQ(e.target.value)}
                placeholder="البحث الشامل..."
                className="flex-1 rounded-lg border border-slate-700 bg-athar-navy px-3 py-2 text-xs text-white"
              />
              <button type="submit" className="rounded-lg bg-athar-gold px-3 py-2 text-xs font-bold text-athar-black">
                بحث
              </button>
            </form>
            <div className="flex flex-col gap-1.5">
              <NavLink to={homePath} end onClick={() => setMenuOpen(false)} className={navClass}>
                الرئيسية
              </NavLink>
              <NavLink to="/majors" onClick={() => setMenuOpen(false)} className={navClass}>
                التخصصات
              </NavLink>
              <NavLink to="/career-paths" onClick={() => setMenuOpen(false)} className={navClass}>
                المسارات المهنية
              </NavLink>
              {user?.role === 'student' && (
                <>
                  <NavLink to="/study-plan" onClick={() => setMenuOpen(false)} className={navClass}>
                    خطتي الدراسية
                  </NavLink>
                  <NavLink to="/ai-assistant" onClick={() => setMenuOpen(false)} className={navClass}>
                    اسأل أثَر AI
                  </NavLink>
                  <NavLink to="/reports" onClick={() => setMenuOpen(false)} className={navClass}>
                    تقاريري
                  </NavLink>
                </>
              )}
              {user?.role === 'admin' && (
                <NavLink to="/admin" onClick={() => setMenuOpen(false)} className={navClass}>
                  لوحة الإدارة
                </NavLink>
              )}
              {user && (
                <NavLink to="/profile" onClick={() => setMenuOpen(false)} className={navClass}>
                  حسابي
                </NavLink>
              )}
              {!user ? (
                <div className="flex gap-2 pt-2">
                  <Link
                    to="/login"
                    onClick={() => setMenuOpen(false)}
                    className="flex-1 text-center rounded-lg border border-athar-gold py-2 text-xs text-athar-gold"
                  >
                    دخول
                  </Link>
                  <Link
                    to="/register"
                    onClick={() => setMenuOpen(false)}
                    className="flex-1 text-center rounded-lg bg-athar-gold py-2 text-xs font-bold text-athar-black"
                  >
                    حساب طالب
                  </Link>
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    setMenuOpen(false);
                  }}
                  className="text-right text-xs text-red-300 pt-2"
                >
                  تسجيل الخروج ({user.full_name})
                </button>
              )}
            </div>
          </div>
        )}
      </header>

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8">
        <Outlet />
      </main>

      <footer className="border-t border-slate-800/80 bg-athar-black/80 py-4 text-center text-xs text-athar-slate">
        ATHAR (أثَر) — منصة التوجيه الأكاديمي والمهاري المدعوم بالأدلة
      </footer>
    </div>
  );
}
