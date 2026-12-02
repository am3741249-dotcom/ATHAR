import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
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
});
