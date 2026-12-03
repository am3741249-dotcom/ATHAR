import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { setAuthTokens } from '../../shared/api/client';
import { AuthProvider } from '../auth/AuthContext';
import { DashboardPage } from './DashboardPage';

function renderDashboard() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <MemoryRouter>
          <DashboardPage />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe('Academic DashboardPage', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    setAuthTokens(null, null);
    sessionStorage.clear();
  });

  it('renders student greeting, real majors, career paths, service links, and honest empty progress', async () => {
    sessionStorage.setItem('athar_csrf_token', 'csrf-1');

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/auth/refresh')) {
        return new Response(
          JSON.stringify({
            access_token: 'tok-1',
            csrf_token: 'csrf-1',
            user: {
              id: 'u1',
              email: 'nora@example.com',
              full_name: 'نورة القحطاني',
              role: 'student',
              is_active: true,
              profile: null,
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/majors')) {
        return new Response(
          JSON.stringify([
            {
              id: 'm-it',
              slug: 'information-technology',
              name_ar: 'تقنية المعلومات',
              name_en: 'Information Technology',
              description_ar: 'تخصص تقنية المعلومات والأنظمة.',
              is_demo: true,
              is_active: true,
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/career-paths')) {
        return new Response(
          JSON.stringify([
            {
              id: 'cp-sec',
              slug: 'network-security-analyst',
              title_ar: 'محلل شبكات وأمن معلومات',
              title_en: 'Network & Security Analyst',
              description_ar: 'مسار حماية الشبكات.',
              is_demo: true,
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/learning-resources')) {
        return new Response(
          JSON.stringify([
            {
              id: 'r1',
              title_ar: 'مختبرات OWASP العملية',
              url: 'https://owasp.org',
              provider: 'OWASP',
              resource_type: 'lab',
              language: 'en',
              is_free: true,
              skill_ids: [],
              addresses_theoretical: false,
              addresses_practical: true,
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/plans') || url.endsWith('/reports') || url.endsWith('/practical-evidences')) {
        return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    renderDashboard();

    expect(await screen.findByText(/أهلًا بك، نورة القحطاني/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getByText('تقنية المعلومات')).toBeInTheDocument();
    });
    expect(screen.getByText('محلل شبكات وأمن معلومات')).toBeInTheDocument();
    expect(screen.getByText('مختبرات OWASP العملية')).toBeInTheDocument();
    expect(
      screen.getByText(/لم يتم تسجيل أي خطط مرفوعة أو تقارير تحليل لحسابك حتى الآن/i),
    ).toBeInTheDocument();

    const majorCard = screen.getByRole('link', { name: /تقنية المعلومات/i });
    expect(majorCard).toHaveAttribute('href', '/majors/information-technology');

    const studyPlanLinks = screen.getAllByRole('link', { name: /تحليل خطتي الدراسية/i });
    expect(studyPlanLinks.length).toBeGreaterThanOrEqual(1);
    expect(studyPlanLinks[0]).toHaveAttribute('href', '/study-plan');
  });

  it('renders honest empty state when no majors exist in the database', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => {
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    renderDashboard();

    expect(
      await screen.findByText(/لا توجد تخصصات منشورة في قاعدة البيانات بعد/i),
    ).toBeInTheDocument();
  });
});
