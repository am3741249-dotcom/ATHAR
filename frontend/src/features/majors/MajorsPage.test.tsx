import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { CybersecurityMajorPage } from './CybersecurityMajorPage';
import { MajorPage } from './MajorPage';
import { MajorsPage } from './MajorsPage';

const FOUR_MAJORS = [
  {
    id: 'm-it',
    slug: 'information-technology',
    name_ar: 'تقنية المعلومات',
    name_en: 'Information Technology',
    description_ar: 'تخصص يجمع بين البرمجة والشبكات وقواعد البيانات.',
    is_demo: true,
    is_active: true,
  },
  {
    id: 'm-cs',
    slug: 'computer-science',
    name_ar: 'علوم الحاسوب',
    name_en: 'Computer Science',
    description_ar: 'تخصص يركّز على الخوارزميات وهياكل البيانات وأنظمة التشغيل.',
    is_demo: false,
    is_active: true,
  },
  {
    id: 'm-ba',
    slug: 'business-administration',
    name_ar: 'إدارة الأعمال',
    name_en: 'Business Administration',
    description_ar: 'تخصص الإدارة الاستراتيجية وتحليل الأعمال والمالية.',
    is_demo: false,
    is_active: true,
  },
  {
    id: 'm-ai',
    slug: 'artificial-intelligence',
    name_ar: 'الذكاء الاصطناعي',
    name_en: 'Artificial Intelligence',
    description_ar: 'تخصص تعلم الآلة والشبكات العصبية ومعالجة اللغات.',
    is_demo: false,
    is_active: true,
  },
];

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

  it('displays all four majors, honest curriculum status, search/filtering, and cybersecurity portal tracks', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/majors')) {
        return new Response(JSON.stringify(FOUR_MAJORS), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        });
      }
      if (url.endsWith('/reference-plans')) {
        return new Response(
          JSON.stringify([
            {
              id: 'rp-it',
              major_id: 'm-it',
              university_id: 'u1',
              plan_scope: 'university_specific',
              university_name_display: 'جامعة تجريبية',
              title_ar: 'خطة تقنية المعلومات التجريبية',
              version: 'DEMO-1',
              total_credits: 24,
              mandatory_credits_required: 18,
              elective_credits_required: 6,
              source_title: 'نموذج',
              source_url: null,
              source_document_ref: 'demo://1',
              academic_year: '2025-2026',
              collected_at: '2026-01-15',
              verification_status: 'verified',
              reviewed_at: '2026-01-15T00:00:00Z',
              is_published: true,
              is_demo: true,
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

    // All 4 academic majors render
    expect(await screen.findByRole('heading', { name: 'تقنية المعلومات' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'علوم الحاسوب' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'إدارة الأعمال' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'الذكاء الاصطناعي' })).toBeInTheDocument();

    // Links point to the 4 dedicated routes
    expect(screen.getByRole('link', { name: /تقنية المعلومات/i })).toHaveAttribute(
      'href',
      '/majors/information-technology',
    );
    expect(screen.getByRole('link', { name: /علوم الحاسوب/i })).toHaveAttribute(
      'href',
      '/majors/computer-science',
    );
    expect(screen.getByRole('link', { name: /إدارة الأعمال/i })).toHaveAttribute(
      'href',
      '/majors/business-administration',
    );
    expect(screen.getByRole('link', { name: /الذكاء الاصطناعي/i })).toHaveAttribute(
      'href',
      '/majors/artificial-intelligence',
    );

    // Honest curriculum status badges
    expect(screen.getByText('خطة مرجعية تجريبية (1)')).toBeInTheDocument();
    expect(screen.getAllByText('دليل تعريفي — لا توجد خطة جامعية منشورة بعد')).toHaveLength(3);

    // Search filters down to Artificial Intelligence
    const searchInput = screen.getByLabelText('ابحث في التخصصات');
    fireEvent.change(searchInput, { target: { value: 'الذكاء' } });
    expect(screen.getByRole('heading', { name: 'الذكاء الاصطناعي' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'إدارة الأعمال' })).not.toBeInTheDocument();

    // Category filter works after clearing search
    fireEvent.change(searchInput, { target: { value: '' } });
    fireEvent.click(screen.getByRole('button', { name: 'إدارة الأعمال' }));
    expect(screen.getByRole('heading', { name: 'إدارة الأعمال' })).toBeInTheDocument();
    expect(screen.queryByRole('heading', { name: 'علوم الحاسوب' })).not.toBeInTheDocument();

    // Reset button restores all 4
    fireEvent.click(screen.getByRole('button', { name: 'الكل' }));
    expect(screen.getByRole('heading', { name: 'علوم الحاسوب' })).toBeInTheDocument();

    // Cybersecurity portal section preserves 7 career tracks & truthful availability
    expect(screen.getByRole('heading', { name: 'اختبار الاختراق' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'أمن الشبكات' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'التحليل الجنائي الرقمي' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'الاستجابة للحوادث' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'أمن التطبيقات' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'أمن السحابة' })).toBeInTheDocument();
    expect(screen.getByRole('heading', { name: 'مركز العمليات الأمنية (SOC)' })).toBeInTheDocument();

    const activeTrackLinks = screen.getAllByRole('link', { name: /استعراض المسار/i });
    expect(activeTrackLinks).toHaveLength(1);
    expect(activeTrackLinks[0]).toHaveAttribute('href', '/career-paths/network-security-analyst');
    expect(screen.getAllByText('غير متاح في بيانات النظام حاليًا')).toHaveLength(6);
  });

  it('shows honest empty catalog state when database has no majors', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async () => {
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    renderWithQuery(<MajorsPage />);
    expect(
      await screen.findByText(/لا توجد تخصصات مفعلة في قاعدة البيانات حاليًا/i),
    ).toBeInTheDocument();
  });

  it('renders dedicated pages for computer-science, business-administration, and artificial-intelligence with honest empty courses', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      const matched = FOUR_MAJORS.find((m) => url.endsWith(`/majors/${m.slug}`));
      if (matched) {
        return new Response(
          JSON.stringify({
            major: matched,
            reference_plans: [],
            career_paths: [],
            featured_courses: [],
            featured_skills: [],
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    for (const major of FOUR_MAJORS.filter((m) => m.slug !== 'information-technology')) {
      const { unmount } = renderWithQuery(
        <Routes>
          <Route path="/majors/:majorId" element={<MajorPage />} />
        </Routes>,
        [`/majors/${major.slug}`],
      );

      expect(await screen.findByRole('heading', { name: major.name_ar })).toBeInTheDocument();
      expect(
        screen.getByText(/دليل تعريفي تعليمي — ليس منهجًا جامعيًا رسميًا/i),
      ).toBeInTheDocument();
      expect(
        screen.getByText(/لا توجد خطط مرجعية أو مقررات جامعية منشورة لهذا التخصص في قاعدة البيانات بعد/i),
      ).toBeInTheDocument();
      expect(
        screen.getByRole('link', { name: /الانتقال إلى خدمة تحليل الخطة الدراسية/i }),
      ).toHaveAttribute('href', `/study-plan?major=${major.id}`);

      unmount();
    }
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
            major: FOUR_MAJORS[0],
            reference_plans: [
              {
                id: 'rp1',
                major_id: 'm-it',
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
