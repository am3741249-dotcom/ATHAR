export type Lang = 'ar' | 'en';

export type PageId =
  | 'dashboard'
  | 'cases'
  | 'create-case'
  | 'case-detail'
  | 'accounts'
  | 'public-posts'
  | 'evidence-vault'
  | 'evidence-integrity'
  | 'chain-of-custody'
  | 'threat-analysis'
  | 'impersonation-analysis'
  | 'platform-reports'
  | 'platform-responses'
  | 'legal-escalations'
  | 'attribution-requests'
  | 'correlation'
  | 'timeline'
  | 'institutions'
  | 'users-permissions'
  | 'root-security'
  | 'reports'
  | 'audit-logs'
  | 'system-config';

export interface Me {
  id: number;
  username: string;
  role: string;
  institution_id: number | null;
  mfa_enabled: boolean;
  permissions?: string[];
  backup_codes_remaining?: number;
  webauthn_count?: number;
  last_login_at?: string | null;
}

export interface CaseItem {
  id: number;
  reference: string;
  title: string;
  description?: string;
  institution_id?: number;
  category: string;
  severity: string;
  priority: string;
  status: string;
  assigned_to_id?: number | null;
  supervisor_id?: number | null;
  legal_reviewer_id?: number | null;
  closure_requested_by_id?: number | null;
  closure_approved_by_id?: number | null;
  closure_reason?: string | null;
  created_at: string;
  updated_at?: string;
}

export interface DashboardSummary {
  cases: number;
  evidence_items: number;
  platform_reports: number;
  legal_requests?: number;
  pending_reviews?: number;
  correlations?: number;
  generated_from_database: boolean;
}

export interface ApiClient {
  request: <T = Record<string, unknown>>(path: string, init?: RequestInit) => Promise<T>;
  download: (path: string, filename: string) => Promise<void>;
}

export interface PageContext {
  api: ApiClient;
  me: Me;
  lang: Lang;
  cases: CaseItem[];
  selectedCaseId: number | '';
  setSelectedCaseId: (id: number | '') => void;
  navigate: (page: PageId) => void;
  refreshGlobal: () => Promise<void>;
  notify: (msg: string, isError?: boolean) => void;
}
