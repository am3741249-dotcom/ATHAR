import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { buildApiUrl, getApiBaseUrl, setAuthTokens } from '../../shared/api/client';
import { AuthProvider } from './AuthContext';
import { RegisterPage } from './AuthPages';

function renderRegister() {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={['/register']}>
        <Routes>
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/plans" element={<div>تم التوجيه إلى مساحة الخطط</div>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>,
  );
}

function fillAndSubmitRegister(name = 'سارة أحمد', email = 'sara@example.com', password = 'Password123!') {
  fireEvent.change(screen.getByLabelText(/الاسم الكامل/i), { target: { value: name } });
  fireEvent.change(screen.getByLabelText(/البريد الإلكتروني/i), { target: { value: email } });
  fireEvent.change(screen.getByLabelText(/كلمة المرور/i), { target: { value: password } });
  fireEvent.click(screen.getByRole('button', { name: /إنشاء الحساب/i }));
}

describe('API URL builder and Student Registration Flow', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    setAuthTokens(null, null);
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

  it('registers student, trims inputs, logs in, and navigates to /plans', async () => {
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

    renderRegister();
    fillAndSubmitRegister('  سارة أحمد  ', '  sara@example.com  ', 'Password123!');

    await waitFor(() => {
      expect(screen.getByText('تم التوجيه إلى مساحة الخطط')).toBeInTheDocument();
    });

    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/auth/register');
    expect(JSON.parse(String(fetchMock.mock.calls[0][1]?.body))).toEqual({
      email: 'sara@example.com',
      password: 'Password123!',
      full_name: 'سارة أحمد',
    });
    expect(fetchMock.mock.calls[1][0]).toBe('/api/v1/auth/login');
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

    renderRegister();
    fillAndSubmitRegister();

    expect(await screen.findByText('البريد الإلكتروني مسجل مسبقًا.')).toBeInTheDocument();
    expect(screen.queryByText('تم التوجيه إلى مساحة الخطط')).not.toBeInTheDocument();
  });

  it('reports INVALID_API_RESPONSE when static site returns HTML instead of JSON', async () => {
    vi.spyOn(globalThis, 'fetch').mockResolvedValueOnce(
      new Response('<!doctype html><html><body>ATHAR</body></html>', {
        status: 200,
        headers: { 'Content-Type': 'text/html' },
      }),
    );

    renderRegister();
    fillAndSubmitRegister();

    expect(await screen.findByText(/استجابة غير صالحة \(ليست JSON\)/i)).toBeInTheDocument();
    expect(screen.queryByText('تم التوجيه إلى مساحة الخطط')).not.toBeInTheDocument();
  });

  it('reports NETWORK_ERROR when backend is unreachable or blocked by CORS', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValueOnce(new TypeError('Failed to fetch'));

    renderRegister();
    fillAndSubmitRegister();

    expect(await screen.findByText(/تعذر الاتصال بالخادم الخلفي/i)).toBeInTheDocument();
    expect(screen.queryByText('تم التوجيه إلى مساحة الخطط')).not.toBeInTheDocument();
  });
});
