import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CybersecurityMajorPage } from './CybersecurityMajorPage';
import { MajorPage } from './MajorPage';
import { MajorsPage } from './MajorsPage';

function renderWithQuery(ui: React.ReactElement, initialEntries = ['/']) {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

describe('Majors, Dynamic MajorPage & Cybersecurity Portal', () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it('renders live majors and marks only system-available cybersecurity tracks as active links', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/majors')) {
        return new Response(
          JSON.stringify([
            {
              id: 'm1',
              slug: 'information-technology',
              name_ar: 'تقنية المعلومات',
              name_en: 'Information Technology',
              description_ar: 'تخصص يجمع بين البرمجة والشبكات وأمن المعلومات.',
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
              id: 'cp1',
              slug: 'full-stack-web-engineer',
              title_ar: 'مهندس تطبيقات الويب المتكاملة',
              title_en: 'Full-Stack Web Engineer',
              description_ar: 'مسار يركز على الويب والخوادم وأمن التطبيقات.',
              is_demo: true,
            },
            {
              id: 'cp2',
              slug: 'network-security-analyst',
              title_ar: 'محلل شبكات وأمن معلومات',
              title_en: 'Network & Security Analyst',
              description_ar: 'مسار يركز على الشبكات وحماية الأنظمة.',
              is_demo: true,
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('{}', { status: 404 });
    });

    renderWithQuery(<MajorsPage />);

    await waitFor(() => {
      expect(screen.getByText('تقنية المعلومات')).toBeInTheDocument();
    });

    const majorLink = screen.getByRole('link', { name: /استعراض الخطة والمسارات/i });
    expect(majorLink).toHaveAttribute('href', '/majors/information-technology');

    // All 7 cybersecurity tracks must be rendered
    expect(screen.getByRole('heading', { name: 'اختبار الاختراق' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'أمن الشبكات' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'التحليل الجنائي الرقمي' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'الاستجابة للحوادث' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'أمن التطبيقات' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'أمن السحابة' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'مركز العمليات الأمنية (SOC)' })).toBeInTheDocument();

    // Only network-security-analyst matches live career-paths
    const activeTrackLinks = screen.getAllByRole('link', { name: /استعراض المسار/i });
    expect(activeTrackLinks).toHaveLength(1);
    expect(activeTrackLinks[0]).toHaveAttribute('href', '/career-paths/network-security-analyst');

    // The remaining 6 tracks must honestly indicate they are not available in system data
    const unavailableBadges = screen.getAllByText('غير متاح في بيانات النظام حاليًا');
    expect(unavailableBadges).toHaveLength(6);

    expect(
      screen.getByText(/كتخصص مستقل: غير مضاف في قاعدة البيانات الحالية/i),
    ).toBeInTheDocument();
  });

  it('renders dedicated Cybersecurity portal with 7 interactive paths and honest educational labels', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/majors')) {
        return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
      }
      if (url.endsWith('/majors/cybersecurity')) {
        return new Response(
          JSON.stringify({ error: { code: 'MAJOR_NOT_FOUND', message_ar: 'التخصص غير موجود.' } }),
          { status: 404, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/career-paths')) {
        return new Response(
          JSON.stringify([
            {
              id: 'cp-net',
              slug: 'network-security-analyst',
              title_ar: 'محلل شبكات وأمن معلومات',
              title_en: 'Network & Security Analyst',
              description_ar: 'مسار معتمد لحماية الشبكات وتحليل الحزم.',
              is_demo: true,
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    renderWithQuery(<CybersecurityMajorPage />);

    expect(await screen.findByRole('button', { name: /اختبار الاختراق/i })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /مركز العمليات الأمنية \(SOC\)/i })).toBeInTheDocument();
    expect(
      screen.getByText(/دليل تعريفي تعليمي — الخطة الجامعية الرسمية لم تُضف بعد/i),
    ).toBeInTheDocument();

    // Switch active cybersecurity path to Network Security and verify live link appears
    fireEvent.click(screen.getByRole('button', { name: /أمن الشبكات/i }));
    await waitFor(() => {
      expect(
        screen.getByRole('link', { name: /فتح المسار الموثق في النظام/i }),
      ).toHaveAttribute('href', '/career-paths/network-security-analyst');
    });
  });

  it('renders dynamic MajorPage grouped by semester and opens interactive course detail dialog', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/majors/information-technology')) {
        return new Response(
          JSON.stringify({
            major: {
              id: 'm1',
              slug: 'information-technology',
              name_ar: 'تقنية المعلومات',
              name_en: 'Information Technology',
              description_ar: 'تخصص تقنية المعلومات.',
              is_demo: true,
              is_active: true,
            },
            reference_plans: [
              {
                id: 'rp1',
                major_id: 'm1',
                university_id: 'u1',
                plan_scope: 'university_specific',
                university_name_display: 'جامعة تجريبية',
                title_ar: 'خطة تقنية المعلومات',
                version: '2026',
                total_credits: 120,
                mandatory_credits_required: 100,
                elective_credits_required: 20,
                source_title: 'الدليل الرسمي',
                source_url: null,
                source_document_ref: 'ref-1',
                academic_year: '2025-2026',
                collected_at: '2026-01-01',
                verification_status: 'verified',
                reviewed_at: '2026-01-02T00:00:00Z',
                is_published: true,
                is_demo: true,
              },
            ],
            career_paths: [],
            featured_courses: [
              {
                id: 'c1',
                university_id: 'u1',
                code: 'IT101',
                title_ar: 'مقدمة في البرمجة',
                title_en: 'Intro to Programming',
                description_ar: 'أساسيات الخوارزميات والبرمجة.',
                credit_hours: '3',
                theory_hours: '2',
                practical_hours: '1',
                level: 1,
                is_demo: true,
                learning_outcomes: [
                  {
                    id: 'lo1',
                    code: 'IT101-LO1',
                    description_ar: 'كتابة برامج أساسية مهيكلة',
                    bloom_level: 'apply',
                    outcome_domain: 'both',
                  },
                ],
              },
            ],
            featured_skills: [],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/reference-plans/rp1')) {
        return new Response(
          JSON.stringify({
            id: 'rp1',
            courses: [
              {
                id: 'rpc1',
                requirement_type: 'mandatory',
                recommended_semester: 1,
                elective_group_code: null,
                course: {
                  id: 'c1',
                  university_id: 'u1',
                  code: 'IT101',
                  title_ar: 'مقدمة في البرمجة',
                  title_en: 'Intro to Programming',
                  description_ar: 'أساسيات الخوارزميات والبرمجة.',
                  credit_hours: '3',
                  theory_hours: '2',
                  practical_hours: '1',
                  level: 1,
                  is_demo: true,
                  learning_outcomes: [
                    {
                      id: 'lo1',
                      code: 'IT101-LO1',
                      description_ar: 'كتابة برامج أساسية مهيكلة',
                      bloom_level: 'apply',
                      outcome_domain: 'both',
                    },
                  ],
                },
              },
            ],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    renderWithQuery(
      <Routes>
        <Route path="/majors/:majorId" element={<MajorPage />} />
      </Routes>,
      ['/majors/information-technology'],
    );

    expect(await screen.findByText('الفصل الدراسي 1')).toBeInTheDocument();
    const courseBtn = await screen.findByRole('button', { name: /مقدمة في البرمجة/i });
    fireEvent.click(courseBtn);

    const dialog = await screen.findByRole('dialog');
    expect(dialog).toBeInTheDocument();
    expect(within(dialog).getByText('أساسيات الخوارزميات والبرمجة.')).toBeInTheDocument();
    expect(within(dialog).getByText('كتابة برامج أساسية مهيكلة')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'إغلاق تفاصيل المقرر' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});
