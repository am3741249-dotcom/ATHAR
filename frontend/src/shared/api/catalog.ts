import { apiFetch } from './client';

export interface UniversityItem {
  id: string;
  code: string;
  name_ar: string;
  name_en: string;
  country: string;
  official_website: string | null;
  is_demo: boolean;
  is_active: boolean;
}

export interface MajorSummary {
  id: string;
  slug: string;
  name_ar: string;
  name_en: string;
  description_ar: string;
  is_demo: boolean;
  is_active: boolean;
}

export interface LearningOutcomeItem {
  id: string;
  code: string;
  description_ar: string;
  bloom_level: string;
  outcome_domain: string;
}

export interface CourseItem {
  id: string;
  university_id: string | null;
  code: string;
  title_ar: string;
  title_en: string | null;
  description_ar: string | null;
  credit_hours: string;
  theory_hours: string;
  practical_hours: string;
  level: number | null;
  is_demo: boolean;
  learning_outcomes?: LearningOutcomeItem[];
}

export interface ReferencePlanSummary {
  id: string;
  major_id: string;
  university_id: string | null;
  plan_scope: string;
  university_name_display: string;
  title_ar: string;
  version: string;
  total_credits: number;
  mandatory_credits_required: number;
  elective_credits_required: number;
  source_title: string;
  source_url: string | null;
  source_document_ref: string | null;
  academic_year: string;
  collected_at: string;
  verification_status: string;
  reviewed_at: string | null;
  is_published: boolean;
  is_demo: boolean;
}

export interface ReferencePlanCourseItem {
  id: string;
  requirement_type: 'mandatory' | 'elective' | 'general' | string;
  recommended_semester: number | null;
  elective_group_code: string | null;
  course: CourseItem;
}

export interface ReferencePlanDetail extends ReferencePlanSummary {
  courses: ReferencePlanCourseItem[];
}

export interface SkillSummary {
  id: string;
  slug: string;
  name_ar: string;
  name_en: string;
  category: string;
  description_ar?: string;
  rubrics?: Array<{
    id: string;
    title_ar: string;
    criterion_description_ar: string;
    minimum_passing_evidence: string;
  }>;
}

export interface CareerPathSummary {
  id: string;
  major_id?: string;
  slug: string;
  title_ar: string;
  title_en: string;
  description_ar: string;
  is_demo: boolean;
}

export interface CareerPathDetail extends CareerPathSummary {
  skills: Array<{
    skill_id: string;
    slug: string;
    name_ar: string;
    name_en: string;
    category: string;
    priority: string;
    requires_practical_mastery: boolean;
    required_rubric_level: string;
  }>;
  rubric_criteria: Array<{
    id: string;
    skill_id: string;
    title_ar: string;
    criterion_description_ar: string;
    minimum_passing_evidence: string;
  }>;
}

export interface MajorDetailResponse {
  major: MajorSummary;
  reference_plans: ReferencePlanSummary[];
  career_paths: CareerPathSummary[];
  featured_courses: CourseItem[];
  featured_skills: SkillSummary[];
}

export interface LearningResourceItem {
  id: string;
  title_ar: string;
  url: string;
  provider: string;
  resource_type: string;
  language: string;
  is_free: boolean;
  skill_ids: string[];
  addresses_theoretical: boolean;
  addresses_practical: boolean;
}

export interface StudentPlanSummary {
  id: string;
  major_id: string;
  original_filename: string;
  page_count: number | null;
  extraction_status: string;
  created_at: string;
  extracted_courses: Array<{
    id: string;
    student_verified: boolean;
  }>;
}

export interface StudentReportSummary {
  id: string;
  status: string;
  alignment_computable: boolean;
  plan_alignment_score: string | null;
  theoretical_coverage_score: string | null;
  practical_curriculum_score: string | null;
  individual_mastery_score: string | null;
  created_at: string;
}

export interface PracticalEvidenceSummary {
  id: string;
  skill_id: string;
  title_ar: string;
  verification_status: string;
  created_at: string;
}

export function fetchUniversities() {
  return apiFetch<UniversityItem[]>('/universities');
}

export function fetchMajors() {
  return apiFetch<MajorSummary[]>('/majors');
}

export function fetchMajorDetail(slugOrId: string) {
  return apiFetch<MajorDetailResponse>(`/majors/${encodeURIComponent(slugOrId)}`);
}

export function fetchReferencePlanDetail(planId: string) {
  return apiFetch<ReferencePlanDetail>(`/reference-plans/${encodeURIComponent(planId)}`);
}

export function fetchPublishedReferencePlans() {
  return apiFetch<ReferencePlanSummary[]>('/reference-plans');
}

export function fetchCareerPaths() {
  return apiFetch<CareerPathSummary[]>('/career-paths');
}

export function fetchCareerPathDetail(slug: string) {
  return apiFetch<CareerPathDetail>(`/career-paths/${encodeURIComponent(slug)}`);
}

export function fetchSkills() {
  return apiFetch<SkillSummary[]>('/skills');
}

export function fetchLearningResources(skillId?: string) {
  const q = skillId ? `?skill_id=${encodeURIComponent(skillId)}` : '';
  return apiFetch<LearningResourceItem[]>(`/learning-resources${q}`);
}

export function fetchMyPlans() {
  return apiFetch<StudentPlanSummary[]>('/plans');
}

export function fetchMyReports() {
  return apiFetch<StudentReportSummary[]>('/reports');
}

export function fetchMyPracticalEvidences() {
  return apiFetch<PracticalEvidenceSummary[]>('/practical-evidences');
}

export type MajorThemeIconKey =
  | 'cyber'
  | 'cs'
  | 'it'
  | 'ai'
  | 'se'
  | 'is'
  | 'business'
  | 'default';

export interface MajorTheme {
  iconKey: MajorThemeIconKey;
  categoryAr: string;
  borderClass: string;
  badgeClass: string;
  accentTextClass: string;
  glowClass: string;
  heroGradientClass: string;
}

export function resolveMajorTheme(slug: string, nameEn = '', nameAr = ''): MajorTheme {
  const haystack = `${slug} ${nameEn} ${nameAr}`.toLowerCase();

  if (
    haystack.includes('cyber') ||
    haystack.includes('الأمن السيبراني') ||
    haystack.includes('أمن المعلومات') ||
    haystack.includes('امن المعلومات')
  ) {
    return {
      iconKey: 'cyber',
      categoryAr: 'الأمن السيبراني والدفاع الرقمي',
      borderClass: 'border-cyan-400/40 hover:border-cyan-300',
      badgeClass: 'border-cyan-400/40 bg-cyan-500/15 text-cyan-200',
      accentTextClass: 'text-cyan-300',
      glowClass: 'shadow-[0_0_40px_rgba(6,182,212,0.14)]',
      heroGradientClass: 'from-athar-navy/95 via-athar-deep to-athar-black',
    };
  }

  if (
    haystack.includes('artificial-intelligence') ||
    haystack.includes('machine-learning') ||
    haystack.includes('الذكاء الاصطناعي') ||
    haystack.includes('data-science')
  ) {
    return {
      iconKey: 'ai',
      categoryAr: 'الذكاء الاصطناعي وعلوم البيانات',
      borderClass: 'border-blue-400/35 hover:border-blue-300',
      badgeClass: 'border-blue-400/35 bg-blue-500/15 text-blue-200',
      accentTextClass: 'text-blue-300',
      glowClass: 'shadow-[0_0_40px_rgba(59,130,246,0.14)]',
      heroGradientClass: 'from-slate-900/95 via-athar-navy to-athar-black',
    };
  }

  if (
    haystack.includes('software-engineering') ||
    haystack.includes('هندسة البرمجيات')
  ) {
    return {
      iconKey: 'se',
      categoryAr: 'هندسة البرمجيات وبناء الأنظمة',
      borderClass: 'border-emerald-400/35 hover:border-emerald-300',
      badgeClass: 'border-emerald-400/35 bg-emerald-500/15 text-emerald-200',
      accentTextClass: 'text-emerald-300',
      glowClass: 'shadow-[0_0_40px_rgba(16,185,129,0.12)]',
      heroGradientClass: 'from-athar-navy/95 via-slate-950 to-athar-black',
    };
  }

  if (
    haystack.includes('computer-science') ||
    haystack.includes('علوم الحاسب')
  ) {
    return {
      iconKey: 'cs',
      categoryAr: 'علوم الحاسب والخوارزميات',
      borderClass: 'border-indigo-400/35 hover:border-indigo-300',
      badgeClass: 'border-indigo-400/35 bg-indigo-500/15 text-indigo-200',
      accentTextClass: 'text-indigo-300',
      glowClass: 'shadow-[0_0_40px_rgba(99,102,241,0.12)]',
      heroGradientClass: 'from-athar-navy/95 via-athar-deep to-athar-black',
    };
  }

  if (
    haystack.includes('business-administration') ||
    haystack.includes('business') ||
    haystack.includes('إدارة الأعمال')
  ) {
    return {
      iconKey: 'business',
      categoryAr: 'الإدارة والأعمال والتحليل المؤسسي',
      borderClass: 'border-emerald-400/35 hover:border-emerald-300',
      badgeClass: 'border-emerald-400/35 bg-emerald-500/15 text-emerald-200',
      accentTextClass: 'text-emerald-300',
      glowClass: 'shadow-[0_0_40px_rgba(16,185,129,0.12)]',
      heroGradientClass: 'from-athar-navy/95 via-emerald-950/30 to-athar-black',
    };
  }

  if (
    haystack.includes('information-systems') ||
    haystack.includes('نظم المعلومات')
  ) {
    return {
      iconKey: 'is',
      categoryAr: 'نظم المعلومات والأعمال الرقمية',
      borderClass: 'border-amber-400/35 hover:border-amber-300',
      badgeClass: 'border-amber-400/35 bg-amber-500/15 text-amber-200',
      accentTextClass: 'text-amber-300',
      glowClass: 'shadow-[0_0_40px_rgba(245,158,11,0.12)]',
      heroGradientClass: 'from-athar-navy/95 via-athar-deep to-athar-black',
    };
  }

  if (
    haystack.includes('information-technology') ||
    haystack.includes('تقنية المعلومات')
  ) {
    return {
      iconKey: 'it',
      categoryAr: 'تقنية المعلومات والبنية الرقمية',
      borderClass: 'border-athar-gold/35 hover:border-cyan-400/60',
      badgeClass: 'border-athar-gold/40 bg-athar-gold/15 text-athar-goldSoft',
      accentTextClass: 'text-athar-gold',
      glowClass: 'shadow-[0_0_40px_rgba(212,175,55,0.12)]',
      heroGradientClass: 'from-athar-navy/95 via-athar-deep to-athar-black',
    };
  }

  return {
    iconKey: 'default',
    categoryAr: 'تخصص أكاديمي وتقني',
    borderClass: 'border-athar-gold/30 hover:border-cyan-400/50',
    badgeClass: 'border-athar-gold/35 bg-athar-gold/10 text-athar-goldSoft',
    accentTextClass: 'text-athar-gold',
    glowClass: 'shadow-[0_0_32px_rgba(6,182,212,0.08)]',
    heroGradientClass: 'from-athar-navy/90 via-athar-deep to-athar-black',
  };
}
