import { useMutation, useQuery } from '@tanstack/react-query';
import {
  AlertTriangle,
  Bot,
  Check,
  CheckCircle2,
  Compass,
  Copy,
  ExternalLink,
  FileText,
  GraduationCap,
  Layers,
  Loader2,
  Lock,
  Send,
  ShieldCheck,
  Sparkles,
  Target,
  Trash2,
} from 'lucide-react';
import { FormEvent, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AIAdviceResponse,
  AIChatMessage,
  AIMode,
  fetchAIStatus,
  requestExplainStudyPlan,
  requestLearningRoadmap,
  requestSkillGapAnalysis,
  requestStudyAdvice,
  sendAIChat,
} from '../../shared/api/ai';
import {
  fetchCareerPaths,
  fetchMajors,
  fetchMyPlans,
} from '../../shared/api/catalog';
import { ApiClientError } from '../../shared/api/client';
import { CyberBackdrop } from '../../shared/components/CyberVisuals';
import { useAuth } from '../auth/AuthContext';

interface ConversationEntry {
  id: string;
  questionLabel: string;
  response: AIAdviceResponse;
}

const SUGGESTED_PROMPTS = [
  'حلّل فجوات مهاراتي.',
  'اشرح مقررات تخصصي.',
  'ابنِ لي خارطة تعلم.',
  'ساعدني في اختيار مسار مهني.',
];

const MODE_TABS: Array<{ key: AIMode; label: string }> = [
  { key: 'chat', label: 'المحادثة الذكية' },
  { key: 'study_advice', label: 'المستشار الدراسي' },
  { key: 'skill_gap', label: 'تحليل فجوات المهارات' },
  { key: 'learning_roadmap', label: 'خارطة التعلم' },
  { key: 'explain_study_plan', label: 'شرح خطتي الدراسية' },
];

const GROUNDING_BADGE: Record<
  AIAdviceResponse['grounding_mode'],
  { label: string; className: string }
> = {
  athar_data: {
    label: 'مبني على بيانات أثَر الأكاديمية',
    className: 'border-emerald-500/40 bg-emerald-950/60 text-emerald-300',
  },
  mixed: {
    label: 'مزيج من بيانات أثَر والإرشاد العام',
    className: 'border-cyan-400/40 bg-cyan-950/50 text-cyan-200',
  },
  general_guidance: {
    label: 'إرشاد تعليمي عام',
    className: 'border-amber-500/40 bg-amber-950/50 text-amber-200',
  },
};

export function AIAssistantPage() {
  const { user } = useAuth();
  const [mode, setMode] = useState<AIMode>('chat');
  const [question, setQuestion] = useState('');
  const [selectedMajor, setSelectedMajor] = useState('');
  const [selectedCareerPath, setSelectedCareerPath] = useState('');
  const [selectedPlanId, setSelectedPlanId] = useState('');
  const [usePersonalContext, setUsePersonalContext] = useState(false);
  const [personalConsent, setPersonalConsent] = useState(false);

  // Roadmap specific inputs
  const [roadmapLevel, setRoadmapLevel] = useState<'beginner' | 'intermediate' | 'advanced'>('beginner');
  const [weeklyHours, setWeeklyHours] = useState('8');
  const [targetMonths, setTargetMonths] = useState('6');
  const [desiredCareerText, setDesiredCareerText] = useState('');

  const [entries, setEntries] = useState<ConversationEntry[]>([]);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const statusQuery = useQuery({
    queryKey: ['ai-status'],
    queryFn: fetchAIStatus,
    retry: false,
  });

  const majorsQuery = useQuery({
    queryKey: ['majors'],
    queryFn: fetchMajors,
    retry: false,
  });

  const careerPathsQuery = useQuery({
    queryKey: ['career-paths'],
    queryFn: fetchCareerPaths,
    retry: false,
  });

  const plansQuery = useQuery({
    queryKey: ['my-plans'],
    queryFn: fetchMyPlans,
    enabled: user?.role === 'student',
    retry: false,
  });

  useEffect(() => {
    if (!selectedMajor && user?.profile?.major_id && majorsQuery.data?.length) {
      const m = majorsQuery.data.find((item) => item.id === user.profile?.major_id);
      if (m) setSelectedMajor(m.slug);
    }
  }, [majorsQuery.data, selectedMajor, user?.profile?.major_id]);

  useEffect(() => {
    if (!selectedCareerPath && user?.profile?.target_career_path_id && careerPathsQuery.data?.length) {
      const cp = careerPathsQuery.data.find(
        (item) => item.id === user.profile?.target_career_path_id,
      );
      if (cp) setSelectedCareerPath(cp.slug);
    }
  }, [careerPathsQuery.data, selectedCareerPath, user?.profile?.target_career_path_id]);

  useEffect(() => {
    if (!selectedPlanId && plansQuery.data?.length) {
      setSelectedPlanId(plansQuery.data[0].id);
    }
  }, [plansQuery.data, selectedPlanId]);

  const aiStatus = statusQuery.data;
  const majors = majorsQuery.data ?? [];
  const careerPaths = careerPathsQuery.data ?? [];
  const plans = plansQuery.data ?? [];
  const isConfigured = Boolean(aiStatus?.configured);

  const askMutation = useMutation({
    mutationFn: async (overridePrompt?: string) => {
      const scope = {
        major_slug_or_id: selectedMajor || null,
        career_path_slug_or_id: selectedCareerPath || null,
        uploaded_plan_id: usePersonalContext && selectedPlanId ? selectedPlanId : null,
        use_personal_context: usePersonalContext,
        personal_context_consent: personalConsent,
      };

      const trimmedQ = (overridePrompt ?? question).trim();

      if (mode === 'chat') {
        if (!trimmedQ) {
          throw new Error('يرجى كتابة سؤالك أولاً.');
        }
        const history: AIChatMessage[] = entries
          .slice(-4)
          .flatMap((entry) => [
            { role: 'user' as const, content: entry.questionLabel },
            { role: 'assistant' as const, content: entry.response.answer },
          ]);
        const res = await sendAIChat({
          ...scope,
          message: trimmedQ,
          history,
        });
        return { label: trimmedQ, response: res };
      }

      if (mode === 'study_advice') {
        const label = trimmedQ || 'استشارة دراسية مخصصة حول وضعي الأكاديمي';
        const res = await requestStudyAdvice({
          ...scope,
          focus_question: trimmedQ || null,
        });
        return { label, response: res };
      }

      if (mode === 'skill_gap') {
        const label =
          trimmedQ || desiredCareerText.trim() || 'تحليل فجوات المهارات للمسار المستهدف';
        const res = await requestSkillGapAnalysis({
          ...scope,
          target_career_text: desiredCareerText.trim() || trimmedQ || null,
        });
        return { label, response: res };
      }

      if (mode === 'learning_roadmap') {
        const label = desiredCareerText.trim()
          ? `بناء خارطة تعلم لمسار: ${desiredCareerText.trim()}`
          : 'بناء خارطة تعلم عملية مخصصة';
        const res = await requestLearningRoadmap({
          ...scope,
          current_level: roadmapLevel,
          weekly_hours: weeklyHours ? Number(weeklyHours) : null,
          target_months: targetMonths ? Number(targetMonths) : null,
          desired_career: desiredCareerText.trim() || trimmedQ || null,
        });
        return { label, response: res };
      }

      const planQuestion = trimmedQ || 'اشرح لي خطتي الدراسية وعلاقتها بمساري المهني.';
      const res = await requestExplainStudyPlan({
        ...scope,
        question: planQuestion,
      });
      return { label: planQuestion, response: res };
    },
    onSuccess: ({ label, response }) => {
      setErrorMsg(null);
      setQuestion('');
      setEntries((prev) => [
        ...prev,
        {
          id: `${Date.now()}-${prev.length}`,
          questionLabel: label,
          response,
        },
      ]);
    },
    onError: (err) => {
      if (err instanceof ApiClientError) {
        setErrorMsg(err.message);
      } else if (err instanceof Error) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('تعذر إتمام الطلب حاليًا.');
      }
    },
  });

  function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    if (!isConfigured) return;
    if (usePersonalContext && !personalConsent) {
      setErrorMsg(
        'يرجى تأكيد الموافقة الصريحة على استخدام بياناتك الأكاديمية أو التحويل إلى الوضع العام.',
      );
      return;
    }
    askMutation.mutate(undefined);
  }

  function handleSuggestedPrompt(promptText: string) {
    setErrorMsg(null);
    setMode('chat');
    setQuestion(promptText);
    if (isConfigured && (!usePersonalContext || personalConsent)) {
      askMutation.mutate(promptText);
    }
  }

  async function handleCopy(entryId: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedId(entryId);
      setTimeout(() => setCopiedId(null), 1800);
    } catch {
      // ignore clipboard errors in restricted browsers
    }
  }

  const activeMajorObj = majors.find((m) => m.slug === selectedMajor);
  const activeCareerObj = careerPaths.find((cp) => cp.slug === selectedCareerPath);
  const activePlanObj = plans.find((p) => p.id === selectedPlanId);

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <section className="relative overflow-hidden rounded-3xl border border-cyan-500/35 bg-gradient-to-bl from-athar-navy/95 via-athar-deep to-athar-black p-6 md:p-8 shadow-[0_0_55px_rgba(6,182,212,0.12)]">
        <CyberBackdrop variant="auth" />
        <div className="relative z-10 flex flex-wrap items-center justify-between gap-4">
          <div className="max-w-3xl space-y-2">
            <span className="inline-flex items-center gap-2 rounded-full border border-cyan-400/35 bg-cyan-500/10 px-3 py-1 text-xs font-semibold text-cyan-200">
              <Bot className="h-3.5 w-3.5 text-cyan-300" />
              مساعد أثَر الذكي — ATHAR AI
            </span>
            <h1 className="text-2xl md:text-3xl font-bold text-white">
              مرحبًا بك في مساعد <span className="text-athar-gold">أثَر</span> الذكي
            </h1>
            <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
              أفهم تخصصك وخطتك الدراسية، وأساعدك على بناء مهاراتك وتحديد مسارك المهني.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {statusQuery.isLoading ? (
              <span className="rounded-full border border-slate-700 bg-athar-navy/80 px-3 py-1 text-xs text-athar-slate">
                جارٍ فحص حالة المزود...
              </span>
            ) : isConfigured ? (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-950/60 px-3 py-1 text-xs text-emerald-300">
                <ShieldCheck className="h-3.5 w-3.5" />
                متصل ({aiStatus?.provider} — {aiStatus?.model})
              </span>
            ) : (
              <span className="inline-flex items-center gap-1.5 rounded-full border border-amber-500/40 bg-amber-950/60 px-3 py-1 text-xs text-amber-200">
                <Lock className="h-3.5 w-3.5" />
                بانتظار تهيئة مزود الذكاء الاصطناعي على الخادم
              </span>
            )}
          </div>
        </div>
      </section>

      {/* Honest Unconfigured Banner */}
      {!statusQuery.isLoading && aiStatus && !aiStatus.configured && (
        <div
          role="status"
          className="flex items-start gap-3 rounded-2xl border border-amber-500/40 bg-amber-950/35 p-5 text-sm text-amber-200"
        >
          <AlertTriangle className="h-5 w-5 shrink-0 text-amber-400 mt-0.5" />
          <div className="space-y-1">
            <p className="font-bold">خدمة الذكاء الاصطناعي تتطلب تهيئة على الخادم الخلفي</p>
            <p className="text-xs text-amber-200/90 leading-relaxed">{aiStatus.message_ar}</p>
            <p className="text-xs text-slate-300">
              يمكنك الاستمرار في استخدام كامل منصة أثَر (استكشاف التخصصات، المسارات المهنية، وتحليل خطتك الدراسية الحتمي) دون الحاجة للذكاء الاصطناعي.
            </p>
          </div>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-12 items-start">
        {/* Main Conversation & Modes Column */}
        <div className="space-y-5 lg:col-span-8">
          {/* Mode Tabs */}
          <div
            role="tablist"
            aria-label="أوضاع مساعد أثَر الذكي"
            className="flex flex-wrap gap-2 rounded-2xl border border-slate-800 bg-athar-navy/70 p-2"
          >
            {MODE_TABS.map((t) => (
              <button
                key={t.key}
                type="button"
                role="tab"
                aria-selected={mode === t.key}
                onClick={() => setMode(t.key)}
                className={`rounded-xl px-3 py-2 text-xs font-semibold transition ${
                  mode === t.key
                    ? 'bg-athar-gold text-athar-black shadow'
                    : 'text-slate-300 hover:bg-athar-black/50 hover:text-cyan-200'
                }`}
              >
                {t.label}
              </button>
            ))}
          </div>

          {/* Empty / Welcome State */}
          {entries.length === 0 ? (
            <section className="rounded-2xl border border-slate-800 bg-athar-navy/55 p-6 space-y-5">
              <div className="space-y-2">
                <h2 className="flex items-center gap-2 text-base font-bold text-cyan-300">
                  <Sparkles className="h-4 w-4" />
                  <span>أسئلة مقترحة للبدء</span>
                </h2>
                <p className="text-xs text-athar-slate">
                  اختر سؤالاً مقترحًا أو اكتب سؤالك بالعربية أو الإنجليزية.
                </p>
              </div>
              <div className="grid gap-2.5 sm:grid-cols-2">
                {SUGGESTED_PROMPTS.map((p) => (
                  <button
                    key={p}
                    type="button"
                    onClick={() => handleSuggestedPrompt(p)}
                    className="text-right rounded-xl border border-cyan-500/25 bg-athar-black/55 px-4 py-3 text-xs sm:text-sm text-slate-200 transition hover:border-cyan-400 hover:text-cyan-200"
                  >
                    {p}
                  </button>
                ))}
              </div>
            </section>
          ) : (
            <div className="space-y-4">
              <div className="flex items-center justify-between">
                <span className="text-xs text-athar-slate">
                  سجل الجلسة الحالية ({entries.length})
                </span>
                <button
                  type="button"
                  onClick={() => setEntries([])}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-3 py-1 text-xs text-slate-300 hover:border-red-400 hover:text-red-200"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  <span>مسح المحادثة</span>
                </button>
              </div>

              {entries.map((entry) => {
                const badge = GROUNDING_BADGE[entry.response.grounding_mode];
                return (
                  <article
                    key={entry.id}
                    className="rounded-2xl border border-slate-800 bg-athar-navy/75 p-5 space-y-4"
                  >
                    <div className="rounded-xl border border-athar-gold/25 bg-athar-black/60 px-4 py-2.5 text-sm font-medium text-athar-goldSoft">
                      {entry.questionLabel}
                    </div>

                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] ${badge.className}`}>
                        <ShieldCheck className="h-3 w-3" />
                        {badge.label}
                      </span>
                      <button
                        type="button"
                        onClick={() => handleCopy(entry.id, entry.response.answer)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-700 px-2.5 py-1 text-[11px] text-slate-300 hover:border-cyan-400"
                      >
                        {copiedId === entry.id ? (
                          <>
                            <Check className="h-3 w-3 text-emerald-400" />
                            <span>تم النسخ</span>
                          </>
                        ) : (
                          <>
                            <Copy className="h-3 w-3" />
                            <span>نسخ الإجابة</span>
                          </>
                        )}
                      </button>
                    </div>

                    <div className="whitespace-pre-wrap text-sm leading-relaxed text-slate-100">
                      {entry.response.answer}
                    </div>

                    {/* Deterministic Skill Gap Breakdown when available */}
                    {entry.response.skill_gap_breakdown && (
                      <div className="rounded-xl border border-cyan-500/25 bg-athar-black/55 p-4 space-y-3">
                        <h3 className="text-xs font-bold text-cyan-300">
                          تحليل فجوات المهارات الحتمي ({entry.response.skill_gap_breakdown.career_path_title_ar})
                        </h3>
                        <div className="grid gap-3 sm:grid-cols-2 text-xs">
                          <div className="space-y-1">
                            <div className="font-semibold text-emerald-300">
                              مهارات مدعومة بأدلة ({entry.response.skill_gap_breakdown.evidenced_skills.length})
                            </div>
                            {entry.response.skill_gap_breakdown.evidenced_skills.length === 0 ? (
                              <p className="text-athar-slate">لا توجد مهارات مثبتة بأدلة بعد.</p>
                            ) : (
                              <ul className="space-y-1 text-slate-200 list-disc list-inside">
                                {entry.response.skill_gap_breakdown.evidenced_skills.map((s) => (
                                  <li key={s.skill_id}>{s.name_ar}</li>
                                ))}
                              </ul>
                            )}
                          </div>
                          <div className="space-y-1">
                            <div className="font-semibold text-amber-300">
                              مهارات ناقصة أو غير موثقة ({entry.response.skill_gap_breakdown.missing_or_unverified_skills.length})
                            </div>
                            {entry.response.skill_gap_breakdown.missing_or_unverified_skills.length === 0 ? (
                              <p className="text-emerald-300">مكتملة!</p>
                            ) : (
                              <ul className="space-y-1 text-slate-200 list-disc list-inside">
                                {entry.response.skill_gap_breakdown.missing_or_unverified_skills.map((s) => (
                                  <li key={s.skill_id}>
                                    {s.name_ar} ({s.priority === 'core' ? 'أساسية' : 'مفضلة'})
                                  </li>
                                ))}
                              </ul>
                            )}
                          </div>
                        </div>
                      </div>
                    )}

                    {/* Internal Citations */}
                    {entry.response.citations.length > 0 && (
                      <div className="space-y-1.5 border-t border-slate-800/80 pt-3">
                        <div className="text-[11px] font-semibold text-athar-slate">المصادر المرتبطة في أثَر:</div>
                        <div className="flex flex-wrap gap-1.5">
                          {entry.response.citations.slice(0, 6).map((c, idx) =>
                            c.route && c.route.startsWith('http') ? (
                              <a
                                key={`${c.label}-${idx}`}
                                href={c.route}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-athar-black/60 px-2.5 py-1 text-[11px] text-cyan-200 hover:border-cyan-400"
                              >
                                <span>{c.label}</span>
                                <ExternalLink className="h-3 w-3" />
                              </a>
                            ) : c.route ? (
                              <Link
                                key={`${c.label}-${idx}`}
                                to={c.route}
                                className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-athar-black/60 px-2.5 py-1 text-[11px] text-athar-goldSoft hover:border-athar-gold"
                              >
                                <span>{c.label}</span>
                              </Link>
                            ) : (
                              <span
                                key={`${c.label}-${idx}`}
                                className="rounded-lg border border-slate-800 bg-athar-black/40 px-2.5 py-1 text-[11px] text-slate-300"
                              >
                                {c.label}
                              </span>
                            ),
                          )}
                        </div>
                      </div>
                    )}

                    {/* Suggested Follow-ups */}
                    {entry.response.suggested_followups.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {entry.response.suggested_followups.map((f) => (
                          <button
                            key={f}
                            type="button"
                            onClick={() => handleSuggestedPrompt(f)}
                            className="rounded-full border border-cyan-500/25 bg-cyan-500/10 px-3 py-1 text-[11px] text-cyan-200 hover:bg-cyan-500/20"
                          >
                            {f}
                          </button>
                        ))}
                      </div>
                    )}

                    <p className="text-[11px] text-athar-slate border-t border-slate-800/60 pt-2">
                      {entry.response.disclaimer_ar}
                    </p>
                  </article>
                );
              })}
            </div>
          )}

          {/* Input & Action Form */}
          <form
            onSubmit={handleSubmit}
            className="rounded-2xl border border-cyan-500/25 bg-athar-navy/80 p-5 space-y-4"
          >
            {errorMsg && (
              <div
                role="alert"
                className="rounded-xl border border-red-500/40 bg-red-950/60 px-4 py-3 text-xs sm:text-sm text-red-200"
              >
                {errorMsg}
              </div>
            )}

            {mode === 'learning_roadmap' && (
              <div className="grid gap-3 sm:grid-cols-4">
                <div>
                  <label htmlFor="roadmap-level" className="block text-xs text-slate-300 mb-1">
                    المستوى الحالي
                  </label>
                  <select
                    id="roadmap-level"
                    value={roadmapLevel}
                    onChange={(e) =>
                      setRoadmapLevel(e.target.value as 'beginner' | 'intermediate' | 'advanced')
                    }
                    className="w-full rounded-xl border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
                  >
                    <option value="beginner">مبتدئ</option>
                    <option value="intermediate">متوسط</option>
                    <option value="advanced">متقدم</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="roadmap-hours" className="block text-xs text-slate-300 mb-1">
                    ساعات أسبوعيًا
                  </label>
                  <input
                    id="roadmap-hours"
                    type="number"
                    min={1}
                    max={60}
                    value={weeklyHours}
                    onChange={(e) => setWeeklyHours(e.target.value)}
                    className="w-full rounded-xl border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
                  />
                </div>
                <div>
                  <label htmlFor="roadmap-months" className="block text-xs text-slate-300 mb-1">
                    المدة (أشهر)
                  </label>
                  <input
                    id="roadmap-months"
                    type="number"
                    min={1}
                    max={24}
                    value={targetMonths}
                    onChange={(e) => setTargetMonths(e.target.value)}
                    className="w-full rounded-xl border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
                  />
                </div>
                <div>
                  <label htmlFor="roadmap-career" className="block text-xs text-slate-300 mb-1">
                    الهدف المهني
                  </label>
                  <input
                    id="roadmap-career"
                    type="text"
                    value={desiredCareerText}
                    onChange={(e) => setDesiredCareerText(e.target.value)}
                    placeholder="مثال: مهندس ذكاء اصطناعي"
                    className="w-full rounded-xl border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
                  />
                </div>
              </div>
            )}

            {mode === 'skill_gap' && (
              <div>
                <label htmlFor="skill-gap-career" className="block text-xs text-slate-300 mb-1">
                  المسمى الوظيفي المستهدف (اختياري بجانب اختيار المسار)
                </label>
                <input
                  id="skill-gap-career"
                  type="text"
                  value={desiredCareerText}
                  onChange={(e) => setDesiredCareerText(e.target.value)}
                  placeholder="مثال: مختبر اختراق أو مهندس تعلم آلة"
                  className="w-full rounded-xl border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
                />
              </div>
            )}

            <div>
              <label htmlFor="ai-question-input" className="block text-xs text-slate-300 mb-1.5">
                {mode === 'chat'
                  ? 'اكتب سؤالك الأكاديمي أو المهني'
                  : 'سؤال أو تفاصيل إضافية (اختياري)'}
              </label>
              <textarea
                id="ai-question-input"
                rows={3}
                maxLength={aiStatus?.max_input_chars ?? 2000}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="مثال: أنا أدرس علوم الحاسوب، وهذه خطتي الدراسية، وأريد أن أصبح مهندس ذكاء اصطناعي. ماذا أفعل؟"
                className="w-full rounded-xl border border-slate-700 bg-athar-black/90 p-3 text-sm text-white placeholder:text-slate-500 focus:border-cyan-400 focus:outline-none"
              />
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3">
              <span className="text-[11px] text-athar-slate">
                {usePersonalContext
                  ? 'الوضع: مخصص (يشمل بياناتك المصرح بها فقط دون أي معرفات شخصية)'
                  : 'الوضع: استشارة عامة بسياق التخصص والمسار المختارين دون إرسال بياناتك الخاصة'}
              </span>

              <button
                type="submit"
                disabled={!isConfigured || askMutation.isPending}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-l from-cyan-400 to-blue-400 px-5 py-2.5 text-sm font-bold text-athar-deep shadow-[0_0_20px_rgba(34,211,238,0.25)] transition hover:brightness-110 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {askMutation.isPending ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>جارٍ التحليل والإجابة...</span>
                  </>
                ) : (
                  <>
                    <Send className="h-4 w-4" />
                    <span>إرسال إلى أثَر AI</span>
                  </>
                )}
              </button>
            </div>
          </form>
        </div>

        {/* Context & Privacy Consent Sidebar */}
        <aside className="space-y-5 lg:col-span-4">
          {/* Context Selector */}
          <section className="rounded-2xl border border-slate-800 bg-athar-navy/75 p-5 space-y-4">
            <h2 className="flex items-center gap-2 text-sm font-bold text-athar-gold">
              <Layers className="h-4 w-4" />
              <span>السياق الأكاديمي المستخدم</span>
            </h2>

            <div>
              <label htmlFor="ai-major-select" className="block text-xs text-slate-300 mb-1">
                التخصص الأكاديمي
              </label>
              <select
                id="ai-major-select"
                value={selectedMajor}
                onChange={(e) => setSelectedMajor(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
              >
                <option value="">بدون تحديد تخصص</option>
                {majors.map((m) => (
                  <option key={m.id} value={m.slug}>
                    {m.name_ar}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label htmlFor="ai-career-select" className="block text-xs text-slate-300 mb-1">
                المسار المهني المستهدف
              </label>
              <select
                id="ai-career-select"
                value={selectedCareerPath}
                onChange={(e) => setSelectedCareerPath(e.target.value)}
                className="w-full rounded-xl border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
              >
                <option value="">بدون تحديد مسار</option>
                {careerPaths.map((cp) => (
                  <option key={cp.id} value={cp.slug}>
                    {cp.title_ar}
                  </option>
                ))}
              </select>
            </div>

            {usePersonalContext && plans.length > 0 && (
              <div>
                <label htmlFor="ai-plan-select" className="block text-xs text-slate-300 mb-1">
                  خطتي الدراسية المرفوعة
                </label>
                <select
                  id="ai-plan-select"
                  value={selectedPlanId}
                  onChange={(e) => setSelectedPlanId(e.target.value)}
                  className="w-full rounded-xl border border-slate-700 bg-athar-black px-3 py-2 text-xs text-white"
                >
                  {plans.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.original_filename} ({p.extracted_courses.length} مقرر)
                    </option>
                  ))}
                </select>
              </div>
            )}

            {/* Loaded Context Summary Chips (Only actual loaded selections) */}
            <div className="space-y-2 border-t border-slate-800 pt-3 text-xs">
              <div className="flex items-center gap-2 text-slate-300">
                <GraduationCap className="h-4 w-4 text-athar-gold shrink-0" />
                <span>التخصص: {activeMajorObj ? activeMajorObj.name_ar : 'غير محدد'}</span>
              </div>
              <div className="flex items-center gap-2 text-slate-300">
                <Target className="h-4 w-4 text-cyan-300 shrink-0" />
                <span>المسار: {activeCareerObj ? activeCareerObj.title_ar : 'غير محدد'}</span>
              </div>
              {usePersonalContext && (
                <div className="flex items-center gap-2 text-slate-300">
                  <FileText className="h-4 w-4 text-emerald-300 shrink-0" />
                  <span>
                    الخطة:{' '}
                    {activePlanObj
                      ? `${activePlanObj.original_filename}`
                      : 'لا توجد خطة مرفوعة'}
                  </span>
                </div>
              )}
            </div>
          </section>

          {/* Privacy & Explicit Consent Card */}
          <section className="rounded-2xl border border-cyan-500/25 bg-athar-navy/75 p-5 space-y-3">
            <h2 className="flex items-center gap-2 text-sm font-bold text-cyan-300">
              <Compass className="h-4 w-4" />
              <span>الخصوصية والموافقة الصريحة</span>
            </h2>
            <p className="text-xs leading-relaxed text-slate-300">
              تُعالج الأسئلة عبر مزود الذكاء الاصطناعي المهيأ على الخادم ({aiStatus?.provider ?? 'المزود المعتمد'}). لا نرسل بريدك الإلكتروني أو معرف حسابك أو ملفات PDF الأصلية مطلقًا.
            </p>

            <label className="flex items-start gap-2.5 rounded-xl border border-slate-800 bg-athar-black/50 p-3 text-xs text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={usePersonalContext}
                onChange={(e) => {
                  const checked = e.target.checked;
                  setUsePersonalContext(checked);
                  if (!checked) setPersonalConsent(false);
                }}
                className="mt-0.5 rounded border-slate-600"
              />
              <span>تضمين سياقي الأكاديمي الشخصي (خطتي المستخرجة، تقاريري، وأدلتي العملية)</span>
            </label>

            {usePersonalContext && (
              <label className="flex items-start gap-2.5 rounded-xl border border-emerald-500/35 bg-emerald-950/25 p-3 text-xs text-emerald-200 cursor-pointer">
                <input
                  type="checkbox"
                  checked={personalConsent}
                  onChange={(e) => setPersonalConsent(e.target.checked)}
                  className="mt-0.5 rounded border-emerald-500"
                />
                <span>
                  أوافق صراحةً على إرسال ملخص مقرراتي ومهاراتي (دون بياناتي الشخصية) إلى مزود AI لتخصيص الإجابة.
                </span>
              </label>
            )}

            {usePersonalContext && personalConsent && (
              <div className="flex items-center gap-1.5 text-[11px] text-emerald-300">
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>الموافقة مفعّلة لهذه الجلسة فقط.</span>
              </div>
            )}
          </section>
        </aside>
      </div>
    </div>
  );
}
