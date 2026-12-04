import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { setAuthTokens } from '../../shared/api/client';
import { AuthProvider } from '../auth/AuthContext';
import { AIAssistantPage } from './AIAssistantPage';

function renderAIAssistant() {
  const qc = new QueryClient({
    defaultOptions: { queries: { retry: false } },
  });
  return render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <MemoryRouter>
          <AIAssistantPage />
        </MemoryRouter>
      </AuthProvider>
    </QueryClientProvider>,
  );
}

describe('AIAssistantPage (مساعد أثَر الذكي)', () => {
  afterEach(() => {
    vi.restoreAllMocks();
    setAuthTokens(null, null);
    sessionStorage.clear();
  });

  it('renders welcome state, suggested prompts, context panel, and unconfigured notice without faking AI', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/ai/status')) {
        return new Response(
          JSON.stringify({
            enabled: false,
            configured: false,
            provider: 'gemini',
            model: 'gemini-3.5-flash-lite',
            message_ar: 'مساعد أثَر الذكي معطّل حاليًا من إعدادات الخادم (ATHAR_AI_ENABLED=false).',
            max_input_chars: 2000,
            rate_limit_per_minute: 10,
            daily_limit_per_user: 50,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/majors')) {
        return new Response(
          JSON.stringify([
            {
              id: 'm1',
              slug: 'computer-science',
              name_ar: 'علوم الحاسوب',
              name_en: 'Computer Science',
              description_ar: 'تخصص علوم الحاسوب.',
              is_demo: false,
              is_active: true,
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    renderAIAssistant();

    expect(
      await screen.findByRole('heading', { name: /مرحبًا بك في مساعد أثَر الذكي/i }),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/أفهم تخصصك وخطتك الدراسية، وأساعدك على بناء مهاراتك وتحديد مسارك المهني/i),
    ).toBeInTheDocument();

    // Suggested prompts
    expect(screen.getByRole('button', { name: 'حلّل فجوات مهاراتي.' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'اشرح مقررات تخصصي.' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'ابنِ لي خارطة تعلم.' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'ساعدني في اختيار مسار مهني.' })).toBeInTheDocument();

    // Unconfigured notice & disabled send button
    expect(
      await screen.findByText(/خدمة الذكاء الاصطناعي تتطلب تهيئة على الخادم الخلفي/i),
    ).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /إرسال إلى أثَر AI/i })).toBeDisabled();
  });

  it('enforces explicit consent for personal context, sends chat request, renders transparency badge, citations, and clear action', async () => {
    sessionStorage.setItem('athar_csrf_token', 'csrf-ai');
    const chatPayloads: Array<Record<string, unknown>> = [];

    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith('/auth/refresh')) {
        return new Response(
          JSON.stringify({
            access_token: 'tok-stu',
            csrf_token: 'csrf-ai',
            user: {
              id: 'u-stu',
              email: 'student@example.com',
              full_name: 'طالب أثَر',
              role: 'student',
              is_active: true,
              profile: null,
            },
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/ai/status')) {
        return new Response(
          JSON.stringify({
            enabled: true,
            configured: true,
            provider: 'gemini',
            model: 'gemini-3.5-flash-lite',
            message_ar: 'مساعد أثَر الذكي جاهز ومتصل بالمزود المعتمد.',
            max_input_chars: 2000,
            rate_limit_per_minute: 10,
            daily_limit_per_user: 50,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/majors')) {
        return new Response(
          JSON.stringify([
            {
              id: 'm-cs',
              slug: 'computer-science',
              name_ar: 'علوم الحاسوب',
              name_en: 'Computer Science',
              description_ar: 'تخصص علوم الحاسوب.',
              is_demo: false,
              is_active: true,
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/plans')) {
        return new Response(
          JSON.stringify([
            {
              id: 'plan-1',
              major_id: 'm-cs',
              original_filename: 'cs_plan.pdf',
              page_count: 2,
              extraction_status: 'extracted',
              created_at: '2026-01-01T00:00:00Z',
              extracted_courses: [{ id: 'ec1', student_verified: true }],
            },
          ]),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/ai/chat')) {
        chatPayloads.push(JSON.parse(String(init?.body || '{}')));
        return new Response(
          JSON.stringify({
            answer: 'إجابة مخصصة بناءً على تخصص علوم الحاسوب وخطتك المعتمدة.',
            mode: 'chat',
            grounding_mode: 'athar_data',
            provider: 'gemini',
            model: 'gemini-3.5-flash-lite',
            context_summary: {
              major_name_ar: 'علوم الحاسوب',
              major_slug: 'computer-science',
              career_path_title_ar: null,
              career_path_slug: null,
              has_verified_reference_plan: true,
              included_personal_context: true,
              verified_courses_count: 1,
              unverified_courses_count: 0,
              evidenced_skills_count: 0,
              reports_count: 0,
            },
            citations: [
              {
                entity_type: 'major',
                id: 'm-cs',
                label: 'تخصص علوم الحاسوب',
                route: '/majors/computer-science',
              },
            ],
            suggested_followups: ['ما المهارات المطلوبة للذكاء الاصطناعي؟'],
            skill_gap_breakdown: null,
            disclaimer_ar: 'إرشادات مساعدة.',
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    renderAIAssistant();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /إرسال إلى أثَر AI/i })).toBeEnabled();
    });

    // Select major
    fireEvent.change(screen.getByLabelText('التخصص الأكاديمي'), {
      target: { value: 'computer-science' },
    });

    // Enable personal context WITHOUT explicit consent -> must block client-side
    fireEvent.click(
      screen.getByLabelText(/تضمين سياقي الأكاديمي الشخصي/i),
    );
    fireEvent.change(screen.getByLabelText(/اكتب سؤالك الأكاديمي أو المهني/i), {
      target: { value: 'كيف أبدأ مسار الذكاء الاصطناعي؟' },
    });
    fireEvent.click(screen.getByRole('button', { name: /إرسال إلى أثَر AI/i }));

    expect(
      await screen.findByText(/يرجى تأكيد الموافقة الصريحة على استخدام بياناتك الأكاديمية/i),
    ).toBeInTheDocument();
    expect(chatPayloads).toHaveLength(0);

    // Give explicit consent and submit
    fireEvent.click(
      screen.getByLabelText(/أوافق صراحةً على إرسال ملخص مقرراتي ومهاراتي/i),
    );
    fireEvent.click(screen.getByRole('button', { name: /إرسال إلى أثَر AI/i }));

    expect(
      await screen.findByText('إجابة مخصصة بناءً على تخصص علوم الحاسوب وخطتك المعتمدة.'),
    ).toBeInTheDocument();
    expect(screen.getByText('مبني على بيانات أثَر الأكاديمية')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'تخصص علوم الحاسوب' })).toHaveAttribute(
      'href',
      '/majors/computer-science',
    );
    expect(chatPayloads).toHaveLength(1);
    expect(chatPayloads[0]).toMatchObject({
      major_slug_or_id: 'computer-science',
      uploaded_plan_id: 'plan-1',
      use_personal_context: true,
      personal_context_consent: true,
    });

    // Clear conversation restores welcome prompt cards
    fireEvent.click(screen.getByRole('button', { name: /مسح المحادثة/i }));
    expect(
      screen.getByRole('button', { name: 'حلّل فجوات مهاراتي.' }),
    ).toBeInTheDocument();
  });

  it('displays server error message cleanly when AI provider request fails', async () => {
    vi.spyOn(globalThis, 'fetch').mockImplementation(async (input) => {
      const url = String(input);
      if (url.endsWith('/ai/status')) {
        return new Response(
          JSON.stringify({
            enabled: true,
            configured: true,
            provider: 'gemini',
            model: 'gemini-3.5-flash-lite',
            message_ar: 'جاهز',
            max_input_chars: 2000,
            rate_limit_per_minute: 10,
            daily_limit_per_user: 50,
          }),
          { status: 200, headers: { 'Content-Type': 'application/json' } },
        );
      }
      if (url.endsWith('/ai/chat')) {
        return new Response(
          JSON.stringify({
            error: {
              code: 'AI_PROVIDER_TIMEOUT',
              message_ar: 'انتهت مهلة الاتصال بمزود الذكاء الاصطناعي. يرجى إعادة المحاولة.',
            },
          }),
          { status: 504, headers: { 'Content-Type': 'application/json' } },
        );
      }
      return new Response('[]', { status: 200, headers: { 'Content-Type': 'application/json' } });
    });

    renderAIAssistant();

    await waitFor(() => {
      expect(screen.getByRole('button', { name: /إرسال إلى أثَر AI/i })).toBeEnabled();
    });

    fireEvent.change(screen.getByLabelText(/اكتب سؤالك الأكاديمي أو المهني/i), {
      target: { value: 'سؤال تجريبي' },
    });
    fireEvent.click(screen.getByRole('button', { name: /إرسال إلى أثَر AI/i }));

    expect(
      await screen.findByText('انتهت مهلة الاتصال بمزود الذكاء الاصطناعي. يرجى إعادة المحاولة.'),
    ).toBeInTheDocument();
  });
});
