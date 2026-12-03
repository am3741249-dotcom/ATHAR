import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiFetch, buildApiUrl, getCsrfToken, setAuthTokens } from '../../shared/api/client';

export interface UserProfile {
  university_id: string | null;
  major_id: string | null;
  target_career_path_id: string | null;
}

export interface AuthUser {
  id: string;
  email: string;
  full_name: string;
  role: 'admin' | 'student';
  is_active: boolean;
  profile: UserProfile | null;
}

interface AuthContextValue {
  user: AuthUser | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<AuthUser>;
  registerStudent: (payload: {
    email: string;
    password: string;
    full_name: string;
  }) => Promise<void>;
  logout: (allSessions?: boolean) => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    async function restore() {
      const csrf = getCsrfToken();
      if (!csrf) {
        if (mounted) setLoading(false);
        return;
      }
      try {
        const res = await fetch(buildApiUrl('/auth/refresh'), {
          method: 'POST',
          credentials: 'include',
          headers: { 'X-CSRF-Token': csrf },
        });
        if (res.ok) {
          const data = await res.json();
          setAuthTokens(data.access_token, data.csrf_token);
          if (mounted) setUser(data.user);
        } else {
          setAuthTokens(null, null);
        }
      } catch {
        // stay logged out
      } finally {
        if (mounted) setLoading(false);
      }
    }
    restore();
    return () => {
      mounted = false;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const data = await apiFetch<{
      access_token: string;
      csrf_token: string;
      user: AuthUser;
    }>('/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
      skipAuthRetry: true,
    });
    setAuthTokens(data.access_token, data.csrf_token);
    setUser(data.user);
    return data.user;
  }, []);

  const registerStudent = useCallback(
    async (payload: { email: string; password: string; full_name: string }) => {
      await apiFetch('/auth/register', {
        method: 'POST',
        body: JSON.stringify(payload),
        skipAuthRetry: true,
      });
    },
    [],
  );

  const logout = useCallback(async (allSessions = false) => {
    const csrf = getCsrfToken();
    try {
      await apiFetch(`/auth/logout?all_sessions=${allSessions}`, {
        method: 'POST',
        headers: csrf ? { 'X-CSRF-Token': csrf } : {},
        skipAuthRetry: true,
      });
    } finally {
      setAuthTokens(null, null);
      setUser(null);
    }
  }, []);

  return (
    <AuthContext.Provider value={{ user, loading, login, registerStudent, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
