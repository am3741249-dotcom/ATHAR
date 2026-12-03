import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { buildApiUrl, getApiBaseUrl, setAuthTokens } from '../../shared/api/client';
import { AuthProvider, useAuth } from './AuthContext';
import { LoginPage, RegisterPage } from './AuthPages';

function AuthStateProbe() {
  const { user, loading } = useAuth();
  if (loading) return <div>loading-session</div>;
  return <div>{user ? `authenticated:${user.email}` : 'guest'}</div>;
}

function renderAuthRoute(
  initialEntry: string | { pathname: string; state?: unknown } = '/register',
) {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={[initialEntry]}>
        <Routes>
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/login" element={<LoginPage />} />
          <Route path="/dashboard" element={<div>تم التوجيه إلى لوحة الطالب الأكاديمية</div>} />
          <Route path="/study-plan" element={<div>تم التوجيه إلى خدمة تحليل الخطة</div>} />
          <Route path="/plans" element={<div>صفحة الخطط</div>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  );
}

function fillAndSubmitRegister(
  name = 'سارة أحمد',
  email = 'sara@example.com',
  password = 'Password123!',
  confirmPassword = password,
) {
  fireEvent.change(screen.getByLabelText(/الاسم الكامل/i), { target: { value: name } });
  fireEvent.change(screen.getByLabelText(/البريد الإلكتروني/i), { target: { value: email } });
  fireEvent.change(screen.getByLabelText(/^كلمة المرور/i, { selector: 'input' }), {
    target: { value: password },
  });
  fireEvent.change(screen.getByLabelText(/^تأكيد كلمة المرور$/i, { selector: 'input' }), {
    target: { value: confirmPassword },
  });
  fireEvent.click(screen.getByRole('button', { name: /إنشاء الحساب/i }));
}

describe('API URL builder and Student Auth Flows', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    setAuthTokens(null, null);
    sessionStorage.clear();
    document.cookie = 'athar_csrf_token=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/';
  });

  it('builds API URLs cleanly for default proxy and VITE_API_BASE_URL overrides', () => {
    expect(getApiBaseUrl('')).toBe('/api/v1');
    expect(buildApiUrl('/auth/register', '')).toBe('/api/v1/auth/register');
    expect(buildApiUrl('auth/register', 'https://athar-api.onrender.com/')).toBe(
      'https://athar-api.onrender.com/api/v1/auth/register',
    );
    expect(buildApiUrl('/auth/login', 'https://athar-api.onrender.com/api/v1/')).toBe(
      'https://athar-api.onrender.com/api/v1/auth/login',
    );
  });

  it('registers student, omits confirmPassword, logs in, and redirects to /dashboard', async () => {
    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            id: '11111111-1111-1111-1111-111111111111',
            email: 'sara@example.com',
            full_name: 'سارة أحمد',
            role: 'student',
            is_active: true,
            profile: null,
          }),
          { status: 201, headers: { 'Content-Type': 'application/json' } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: 'access-tok',
            token_type: 'bearer',
            csrf_token: 'csrf-tok',
            user: {
              id: '11111111-1111-1111-1111-111111111111',
              email: 'sara@example.com',
              full_name: 'سارة أحمد',
              role: 'student',
              is_active: true,
              profile: null,
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );

    renderAuthRoute('/register');
    fillAndSubmitRegister('  سارة أحمد  ', '  sara@example.com  ', 'Password123!', 'Password123!');

    await waitFor(() => {
      expect(screen.getByText('تم التوجيه إلى لوحة الطالب الأكاديمية')).toBeInTheDocument();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/auth/register');
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual({
      email: 'sara@example.com',
      password: 'Password123!',
      full_name: 'سارة أحمد',
    });
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/auth/login');
    expect(sessionStorage.getItem('athar_csrf_token')).toBe('csrf-tok');
    expect(JSON.stringify(sessionStorage)).not.toContain('access-tok');
  });

  it('rejects mismatched password confirmation client-side without calling API', async () => {
    const fetchMock = vi.spyOn(globalThis, 'fetch');

    renderAuthRoute('/register');
    fillAndSubmitRegister('سارة أحمد', 'sara@example.com', 'Password123!', 'DifferentPass123!');

    expect(await screen.findByText('تأكيد كلمة المرور غير مطابق لكلمة المرور.')).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it('toggles password visibility on login page', () => {
    renderAuthRoute('/login');
    const loginPwInput = screen.getByLabelText(/^كلمة المرور/i, {
      selector: 'input',
    }) as HTMLInputElement;
    expect(loginPwInput.type).toBe('password');

    fireEvent.click(screen.getByRole('button', { name: 'إظهار كلمة المرور' }));
    expect(loginPwInput.type).toBe('text');
    fireEvent.click(screen.getByRole('button', { name: 'إخفاء كلمة المرور' }));
    expect(loginPwInput.type).toBe('password');
  });

  it('submits login form, handles 401 error, and redirects to /dashboard on success', async () => {
    const fetchMock = vi
      .spyOn(globalThis, 'fetch')
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            error: {
              code: 'INVALID_CREDENTIALS',
              message_ar: 'البريد الإلكتروني أو كلمة المرور غير صحيحة.',
              details: {},
            },
          }),
          { status: 401, headers: { 'Content-Type': 'application/json' } },
        ),
      )
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: 'access-tok',
            token_type: 'bearer',
            csrf_token: 'csrf-tok',
            user: {
              id: '11111111-1111-1111-1111-111111111111',
              email: 'sara@example.com',
              full_name: 'سارة أحمد',
              role: 'student',
              is_active: true,
              profile: null,
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        ),
      );

    renderAuthRoute('/login');
    fireEvent.change(screen.getByLabelText(/البريد الإلكتروني/i), {
      target: { value: '  sara@example.com  ' },
    });
    fireEvent.change(screen.getByLabelText(/^كلمة المرور/i, { selector: 'input' }), {
      target: { value: 'WrongPass123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /^دخول$/i }));

    expect(
      await screen.findByText('البريد الإلكتروني أو كلمة المرور غير صحيحة.'),
    ).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/^كلمة المرور/i, { selector: 'input' }), {
      target: { value: 'Password123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /^دخول$/i }));

    await waitFor(() => {
      expect(screen.getByText('تم التوجيه إلى لوحة الطالب الأكاديمية')).toBeInTheDocument();
    });
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(JSON.parse(String(fetchMock.mock.calls[1][1]?.body))).toEqual({
      email: 'sara@example.com',
      password: 'Password123!',
    });
  });

  it('preserves intended destination on login when redirected from a protected page', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          access_token: 'access-tok',
          token_type: 'bearer',
          csrf_token: 'csrf-tok',
          user: {
            id: '11111111-1111-1111-1111-111111111111',
            email: 'sara@example.com',
            full_name: 'سارة أحمد',
            role: 'student',
            is_active: true,
            profile: null,
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    renderAuthRoute({ pathname: '/login', state: { from: { pathname: '/study-plan' } } });
    fireEvent.change(screen.getByLabelText(/البريد الإلكتروني/i), {
      target: { value: 'sara@example.com' },
    });
    fireEvent.change(screen.getByLabelText(/^كلمة المرور/i, { selector: 'input' }), {
      target: { value: 'Password123!' },
    });
    fireEvent.click(screen.getByRole('button', { name: /^دخول$/i }));

    await waitFor(() => {
      expect(screen.getByText('تم التوجيه إلى خدمة تحليل الخطة')).toBeInTheDocument();
    });
  });

  it('restores authenticated session on reload using stored CSRF token without storing access token', async () => {
    sessionStorage.setItem('athar_csrf_token', 'stored-csrf');
    const fetchMock = vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          access_token: 'restored-access',
          token_type: 'bearer',
          csrf_token: 'rotated-csrf',
          user: {
            id: '11111111-1111-1111-1111-111111111111',
            email: 'sara@example.com',
            full_name: 'سارة أحمد',
            role: 'student',
            is_active: true,
            profile: null,
          },
        }),
        { status: 200, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    render(
      <AuthProvider>
        <AuthStateProbe />
      </AuthProvider>,
    );

    expect(await screen.findByText('authenticated:sara@example.com')).toBeInTheDocument();
    expect(fetchMock).toHaveBeenCalledWith('/api/v1/auth/refresh', expect.objectContaining({
      method: 'POST',
      headers: { 'X-CSRF-Token': 'stored-csrf' },
    }));
    expect(sessionStorage.getItem('athar_csrf_token')).toBe('rotated-csrf');
  });

  it('displays backend Arabic error message on 409 EMAIL_EXISTS without navigating', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response(
        JSON.stringify({
          error: {
            code: 'EMAIL_EXISTS',
            message_ar: 'البريد الإلكتروني مسجل مسبقًا.',
            details: {},
          },
        }),
        { status: 409, headers: { 'Content-Type': 'application/json' } },
      ),
    );

    renderAuthRoute('/register');
    fillAndSubmitRegister();

    expect(await screen.findByText('البريد الإلكتروني مسجل مسبقًا.')).toBeInTheDocument();
    expect(screen.queryByText('تم التوجيه إلى لوحة الطالب الأكاديمية')).not.toBeInTheDocument();
  });

  it('reports INVALID_API_RESPONSE when static site returns HTML instead of JSON', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('<!doctype html><html><body>ATHAR</body></html>', {
        status: 200,
        headers: { 'Content-Type': 'text/html' },
      }),
    );

    renderAuthRoute('/register');
    fillAndSubmitRegister();

    expect(await screen.findByText(/استجابة غير صالحة \(ليست JSON\)/i)).toBeInTheDocument();
    expect(screen.queryByText('تم التوجيه إلى لوحة الطالب الأكاديمية')).not.toBeInTheDocument();
  });

  it('reports NETWORK_ERROR when backend is unreachable or blocked by CORS', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new TypeError('Failed to fetch'));

    renderAuthRoute('/register');
    fillAndSubmitRegister();

    expect(await screen.findByText(/تعذر الاتصال بالخادم الخلفي/i)).toBeInTheDocument();
    expect(screen.queryByText('تم التوجيه إلى لوحة الطالب الأكاديمية')).not.toBeInTheDocument();
  });
});
