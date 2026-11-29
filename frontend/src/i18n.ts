import type { Lang, PageId } from './types';

export const PAGE_TITLES: Record<PageId, { ar: string; en: string; group: 'workspace' | 'forensics' | 'enforcement' | 'admin' }> = {
  dashboard: { ar: 'لوحة التحقيقات', en: 'Investigation Dashboard', group: 'workspace' },
  cases: { ar: 'القضايا', en: 'Cases', group: 'workspace' },
  'create-case': { ar: 'إنشاء قضية', en: 'Create Case', group: 'workspace' },
  'case-detail': { ar: 'تفاصيل القضية', en: 'Case Details', group: 'workspace' },
  accounts: { ar: 'الحسابات المبلّغ عنها', en: 'Reported Accounts', group: 'workspace' },
  'public-posts': { ar: 'المحتوى العام', en: 'Public Posts', group: 'workspace' },
  'evidence-vault': { ar: 'خزنة الأدلة', en: 'Evidence Vault', group: 'forensics' },
  'evidence-integrity': { ar: 'سلامة الأدلة', en: 'Evidence Integrity', group: 'forensics' },
  'chain-of-custody': { ar: 'سلسلة الحيازة', en: 'Chain of Custody', group: 'forensics' },
  'threat-analysis': { ar: 'تحليل التهديدات', en: 'Threat Analysis', group: 'forensics' },
  'impersonation-analysis': { ar: 'تحليل الانتحال', en: 'Impersonation Analysis', group: 'forensics' },
  'platform-reports': { ar: 'بلاغات المنصات', en: 'Platform Reports', group: 'enforcement' },
  'platform-responses': { ar: 'ردود المنصات', en: 'Platform Responses', group: 'enforcement' },
  'legal-escalations': { ar: 'التصعيد القانوني', en: 'Legal Escalations', group: 'enforcement' },
  'attribution-requests': { ar: 'طلبات الإسناد القانونية', en: 'Attribution Requests', group: 'enforcement' },
  correlation: { ar: 'ارتباط الاستخبارات', en: 'Intelligence Correlation', group: 'enforcement' },
  timeline: { ar: 'الخط الزمني للتحقيق', en: 'Investigation Timeline', group: 'enforcement' },
  institutions: { ar: 'المؤسسات', en: 'Institutions', group: 'admin' },
  'users-permissions': { ar: 'المستخدمون والصلاحيات', en: 'Users & Permissions', group: 'admin' },
  'root-security': { ar: 'أمان Root Owner والجلسات', en: 'Root Owner & Security', group: 'admin' },
  reports: { ar: 'التقارير والتصدير', en: 'Reports', group: 'admin' },
  'audit-logs': { ar: 'سجلات التدقيق', en: 'Audit Logs', group: 'admin' },
  'system-config': { ar: 'إعدادات النظام', en: 'System Configuration', group: 'admin' },
};

export const GROUP_LABELS: Record<'workspace' | 'forensics' | 'enforcement' | 'admin', { ar: string; en: string }> = {
  workspace: { ar: 'مساحة التحقيق', en: 'Investigation Workspace' },
  forensics: { ar: 'الأدلة والتحليل', en: 'Forensics & Intelligence' },
  enforcement: { ar: 'البلاغات والقانون', en: 'Reporting & Legal' },
  admin: { ar: 'الإدارة والحوكمة', en: 'Governance & Admin' },
};

const DICT: Record<string, { ar: string; en: string }> = {
  appTitle: { ar: 'منصة الدفاع السيبراني — SMTII', en: 'Cyber Defense Platform — SMTII' },
  appSubtitle: { ar: 'وحدة استخبارات وتحقيقات التهديدات على وسائل التواصل · جميع النتائج استشارية وتخضع للمراجعة البشرية', en: 'Social Media Threat Intelligence & Investigation · Advisory & Human-Reviewed' },
  logout: { ar: 'تسجيل الخروج', en: 'Sign Out' },
  refresh: { ar: 'تحديث', en: 'Refresh' },
  loading: { ar: 'جاري التحميل...', en: 'Loading...' },
  activeCase: { ar: 'القضية النشطة', en: 'Active Case' },
  selectCase: { ar: 'اختر قضية', en: 'Select a case' },
  noCases: { ar: 'لا توجد قضايا ضمن نطاق صلاحياتك.', en: 'No cases within your authorized scope.' },
  noRecords: { ar: 'لا توجد سجلات حالياً.', en: 'No records found.' },
  search: { ar: 'بحث...', en: 'Search...' },
  filter: { ar: 'تصفية', en: 'Filter' },
  prev: { ar: 'السابق', en: 'Previous' },
  next: { ar: 'التالي', en: 'Next' },
  confirm: { ar: 'تأكيد', en: 'Confirm' },
  cancel: { ar: 'إلغاء', en: 'Cancel' },
  footerNotice: {
    ar: 'النظام يوثق المعلومات العامة المقدمة قانونياً ولا يتجاوز صلاحيات المنصات أو الخصوصية أو الإجراءات القانونية. كل نتيجة تحليلية أو ارتباط يبقى مؤشراً استشارياً بحاجة لمراجعة بشرية ولا يثبت الهوية الحقيقية.',
    en: 'This platform documents lawfully submitted public information and never bypasses platform controls, privacy, or legal due process. Every analytical finding and correlation is advisory, requires human review, and never establishes real-world identity.',
  },
  serverResult: { ar: 'النتيجة الأخيرة من الخادم', en: 'Latest Server Response' },
};

export function t(lang: Lang, key: string): string {
  return DICT[key]?.[lang] ?? key;
}

export function canAccessPage(role: string, page: PageId): boolean {
  if (role === 'ROOT_OWNER') return true;
  if (page === 'institutions' || page === 'system-config') return false;
  if (page === 'users-permissions') return ['SECURITY_DIRECTOR', 'CASE_MANAGER'].includes(role);
  if (page === 'audit-logs') return ['SECURITY_DIRECTOR', 'AUDITOR'].includes(role);
  if (page === 'reports') return ['SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER', 'AUDITOR'].includes(role);
  if (page === 'create-case') return ['SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR'].includes(role);
  if (page === 'attribution-requests') return ['SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER', 'AUDITOR'].includes(role);
  return true;
}
