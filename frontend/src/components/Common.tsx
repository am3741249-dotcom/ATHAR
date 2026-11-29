import type { CaseItem, Lang } from '../types';
import { t } from '../i18n';

export function CasePicker({
  cases,
  selected,
  onChange,
  lang,
}: {
  cases: CaseItem[];
  selected: number | '';
  onChange: (id: number | '') => void;
  lang: Lang;
}) {
  return (
    <label className="case-picker">
      {t(lang, 'activeCase')}
      <select
        value={selected}
        onChange={(e) => onChange(e.target.value ? Number(e.target.value) : '')}
        aria-label={t(lang, 'activeCase')}
      >
        <option value="">{t(lang, 'selectCase')}</option>
        {cases.map((c) => (
          <option key={c.id} value={c.id}>
            #{c.id} · {c.reference} — {c.title} ({c.status})
          </option>
        ))}
      </select>
    </label>
  );
}

export function StatusBadge({ value }: { value: string }) {
  const v = (value || '').toUpperCase();
  let cls = 'badge-neutral';
  if (['CRITICAL', 'URGENT', 'THREAT', 'EXTORTION', 'INFECTED', 'REJECTED', 'FAILED'].includes(v)) cls = 'badge-danger';
  else if (['HIGH', 'ESCALATED', 'NO_RESPONSE', 'PENDING', 'NEEDS_HUMAN_REVIEW', 'POTENTIAL_IMPERSONATION_REVIEW', 'LEGAL_HOLD'].includes(v)) cls = 'badge-warn';
  else if (['RESOLVED', 'CLOSED', 'APPROVED', 'CONFIRMED', 'VERIFIED_OFFICIAL', 'CLEAN', 'CLEAN_HEURISTIC_ONLY', 'CONTENT_REMOVED', 'PASS'].includes(v)) cls = 'badge-ok';
  else if (['UNDER_INVESTIGATION', 'SUBMITTED', 'UNDER_REVIEW', 'SEALED', 'TRIAGED'].includes(v)) cls = 'badge-info';
  return <span className={`state ${cls}`}>{value}</span>;
}

export function PaginationBar({
  page,
  pageSize,
  total,
  onPage,
  lang,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPage: (p: number) => void;
  lang: Lang;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  return (
    <div className="pagination-bar">
      <button className="secondary small" disabled={page <= 1} onClick={() => onPage(page - 1)}>
        {t(lang, 'prev')}
      </button>
      <span className="muted">
        {page} / {totalPages} ({total})
      </span>
      <button className="secondary small" disabled={page >= totalPages} onClick={() => onPage(page + 1)}>
        {t(lang, 'next')}
      </button>
    </div>
  );
}

export function ConfirmModal({
  open,
  title,
  message,
  onConfirm,
  onCancel,
  lang,
}: {
  open: boolean;
  title: string;
  message: string;
  onConfirm: () => void;
  onCancel: () => void;
  lang: Lang;
}) {
  if (!open) return null;
  return (
    <div className="modal-backdrop" role="dialog" aria-modal="true" aria-label={title}>
      <div className="modal-card">
        <h3>{title}</h3>
        <p className="muted">{message}</p>
        <div className="button-row">
          <button onClick={onConfirm}>{t(lang, 'confirm')}</button>
          <button className="secondary" onClick={onCancel}>{t(lang, 'cancel')}</button>
        </div>
      </div>
    </div>
  );
}

export function LoadingBox({ lang }: { lang: Lang }) {
  return <div className="loading-box" role="status">{t(lang, 'loading')}</div>;
}

export function ResultPanel({ data, lang }: { data: unknown; lang: Lang }) {
  if (data === null || data === undefined) return null;
  return (
    <div className="result-list">
      <h3>{t(lang, 'serverResult')}</h3>
      <pre dir="ltr">{JSON.stringify(data, null, 2)}</pre>
    </div>
  );
}
