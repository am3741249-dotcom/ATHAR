import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { AppRoutes } from './App';
import { AuthProvider } from './features/auth/AuthContext';

function renderWithRouter(initialPath = '/') {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <MemoryRouter initialEntries={[initialPath]}>
          <AppRoutes />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe('ATHAR MVP Frontend Shell & Routes', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    sessionStorage.clear();
  });

  it('renders Arabic RTL landing page with global search and major CTA', () => {
    renderWithRouter('/');
    expect(screen.getByText(/ATHAR \| أثَر/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/البحث الشامل/i)).toBeInTheDocument();
    expect(screen.getByText(/استعرض تخصص تقنية المعلومات/i)).toBeInTheDocument();
  });

  it('redirects /index.html (with or without query params) to landing page', () => {
    renderWithRouter('/index.html?utm_source=chatgpt.com');
    expect(screen.getByText(/اكتشف أثر خطتك الجامعية/i)).toBeInTheDocument();
    expect(screen.getByText(/استعرض تخصص تقنية المعلومات/i)).toBeInTheDocument();
  });

  it('renders a localized not found page for unknown routes', () => {
    renderWithRouter('/unknown-page');
    expect(screen.getByRole('heading', { name: /الصفحة غير موجودة/i })).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /العودة إلى الرئيسية/i })).toHaveAttribute('href', '/');
  });

  it('renders student login and registration routes', () => {
    renderWithRouter('/login');
    expect(screen.getByRole('heading', { name: /تسجيل الدخول/i })).toBeInTheDocument();

    renderWithRouter('/register');
    expect(screen.getByRole('heading', { name: /إنشاء حساب طالب/i })).toBeInTheDocument();
  });

  it('renders majors catalog and cybersecurity spotlight at /majors and /majors/cybersecurity', () => {
    renderWithRouter('/majors');
    expect(screen.getByRole('heading', { name: /التخصصات المعتمدة وجناح/i })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: /اختبار الاختراق/i })).toBeInTheDocument();

    renderWithRouter('/majors/cybersecurity');
    expect(screen.getByRole('heading', { name: /مسارات الأمن السيبراني التخصصية/i })).toBeInTheDocument();
  });

  it('redirects unauthenticated users from protected /dashboard, /study-plan, and /ai-assistant to /login', async () => {
    renderWithRouter('/dashboard');
    expect(await screen.findByRole('heading', { name: /تسجيل الدخول/i })).toBeInTheDocument();

    renderWithRouter('/study-plan');
    expect(await screen.findAllByRole('heading', { name: /تسجيل الدخول/i })).not.toHaveLength(0);

    renderWithRouter('/ai-assistant');
    expect(await screen.findAllByRole('heading', { name: /تسجيل الدخول/i })).not.toHaveLength(0);
  });

  it('toggles mobile navigation drawer cleanly', () => {
    renderWithRouter('/');
    const menuBtn = screen.getByRole('button', { name: 'القائمة' });
    expect(menuBtn).toHaveAttribute('aria-expanded', 'false');
    fireEvent.click(menuBtn);
    expect(menuBtn).toHaveAttribute('aria-expanded', 'true');
  });
});
