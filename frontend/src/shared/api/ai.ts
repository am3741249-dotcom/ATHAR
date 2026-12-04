import { apiFetch } from './client';

export interface AIStatusResponse {
  enabled: boolean;
  configured: boolean;
  provider: string;
  model: string;
  message_ar: string;
  max_input_chars: number;
  rate_limit_per_minute: number;
  daily_limit_per_user: number;
}

export interface AIChatMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface AIContextScopePayload {
  major_slug_or_id?: string | null;
  career_path_slug_or_id?: string | null;
  uploaded_plan_id?: string | null;
  use_personal_context: boolean;
  personal_context_consent: boolean;
}

export interface AISourceCitation {
  entity_type: 'major' | 'course' | 'career_path' | 'skill' | 'learning_resource' | 'plan' | 'report';
  id: string | null;
  label: string;
  route: string | null;
}

export interface AIContextSummary {
  major_name_ar: string | null;
  major_slug: string | null;
  career_path_title_ar: string | null;
  career_path_slug: string | null;
  has_verified_reference_plan: boolean;
  included_personal_context: boolean;
  verified_courses_count: number;
  unverified_courses_count: number;
  evidenced_skills_count: number;
  reports_count: number;
}

export interface SkillGapItem {
  skill_id: string;
  name_ar: string;
  name_en: string;
  priority: string;
  status: 'verified_evidence' | 'pending_review' | 'missing_or_unverified';
  requires_practical_mastery: boolean;
}

export interface SkillGapBreakdown {
  career_path_title_ar: string;
  evidenced_skills: SkillGapItem[];
  pending_skills: SkillGapItem[];
  missing_or_unverified_skills: SkillGapItem[];
  recommended_resources: AISourceCitation[];
}

export type AIMode =
  | 'chat'
  | 'study_advice'
  | 'skill_gap'
  | 'learning_roadmap'
  | 'explain_study_plan';

export interface AIAdviceResponse {
  answer: string;
  mode: AIMode;
  grounding_mode: 'athar_data' | 'mixed' | 'general_guidance';
  provider: string;
  model: string;
  context_summary: AIContextSummary;
  citations: AISourceCitation[];
  suggested_followups: string[];
  skill_gap_breakdown: SkillGapBreakdown | null;
  disclaimer_ar: string;
}

export function fetchAIStatus() {
  return apiFetch<AIStatusResponse>('/ai/status');
}

export function sendAIChat(
  payload: AIContextScopePayload & {
    message: string;
    history: AIChatMessage[];
  },
) {
  return apiFetch<AIAdviceResponse>('/ai/chat', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function requestStudyAdvice(
  payload: AIContextScopePayload & {
    focus_question?: string | null;
  },
) {
  return apiFetch<AIAdviceResponse>('/ai/study-advice', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function requestSkillGapAnalysis(
  payload: AIContextScopePayload & {
    target_career_text?: string | null;
  },
) {
  return apiFetch<AIAdviceResponse>('/ai/skill-gap-analysis', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function requestLearningRoadmap(
  payload: AIContextScopePayload & {
    current_level: 'beginner' | 'intermediate' | 'advanced';
    weekly_hours?: number | null;
    target_months?: number | null;
    desired_career?: string | null;
  },
) {
  return apiFetch<AIAdviceResponse>('/ai/learning-roadmap', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}

export function requestExplainStudyPlan(
  payload: AIContextScopePayload & {
    question?: string | null;
  },
) {
  return apiFetch<AIAdviceResponse>('/ai/explain-study-plan', {
    method: 'POST',
    body: JSON.stringify(payload),
  });
}
