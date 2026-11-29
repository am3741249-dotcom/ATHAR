from __future__ import annotations
import json, re
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (
    Case, SocialAccount, PublicContent, Evidence, IntelligenceCorrelation, utcnow,
)
from ..schemas import CorrelationCreate, CorrelationReview
from ..security import Principal, require_roles, require_authenticated
from ..helpers import is_root, audit, get_case, visible_cases_query

router = APIRouter(tags=['Intelligence Correlation'])

_URL_EXTRACT_RE = re.compile(r'https?://[^\s<>"\'\)]+', re.I)

@router.post('/api/v1/correlations')
def create_correlation(
    payload: CorrelationCreate,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'INVESTIGATOR')),
):
    if payload.source_case_id == payload.target_case_id:
        raise HTTPException(422, 'Source and target cases must be different')
    src = get_case(db, payload.source_case_id, user)
    tgt = get_case(db, payload.target_case_id, user)
    if src.institution_id != tgt.institution_id:
        raise HTTPException(403, 'Correlations cannot cross institution boundaries')
    for eid in payload.evidence_ids:
        ev = db.scalar(select(Evidence).where(Evidence.id == eid, Evidence.case_id.in_([src.id, tgt.id])))
        if not ev:
            raise HTTPException(422, f'Evidence {eid} does not belong to either correlated case')
    item = IntelligenceCorrelation(
        institution_id=src.institution_id,
        source_case_id=src.id,
        target_case_id=tgt.id,
        correlation_type=payload.correlation_type,
        related_records_json=json.dumps(payload.related_records, ensure_ascii=False),
        evidence_ids_json=json.dumps(payload.evidence_ids),
        reason=payload.reason,
        confidence=payload.confidence,
        limitations=payload.limitations,
        created_by_id=user.id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    audit(db, user, 'CORRELATION_CREATED', 'CORRELATION', item.id, f'{src.id}<->{tgt.id}:{item.correlation_type}')
    return _serialize_correlation(item)

@router.get('/api/v1/correlations')
def list_correlations(
    case_id: int | None = None,
    reviewer_status: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
    user: Principal = Depends(require_authenticated),
):
    accessible_ids = set(db.scalars(visible_cases_query(select(Case.id), user)).all())
    if not accessible_ids:
        return {'items': [], 'page': page, 'page_size': page_size, 'total': 0}
    q = select(IntelligenceCorrelation).where(
        IntelligenceCorrelation.source_case_id.in_(accessible_ids),
        IntelligenceCorrelation.target_case_id.in_(accessible_ids),
    )
    if not is_root(user):
        q = q.where(IntelligenceCorrelation.institution_id == user.institution_id)
    if case_id is not None:
        q = q.where((IntelligenceCorrelation.source_case_id == case_id) | (IntelligenceCorrelation.target_case_id == case_id))
    if reviewer_status:
        q = q.where(IntelligenceCorrelation.reviewer_status == reviewer_status)
    all_rows = db.scalars(q.order_by(IntelligenceCorrelation.created_at.desc())).all()
    total = len(all_rows)
    sliced = all_rows[(page - 1) * page_size: page * page_size]
    return {
        'items': [_serialize_correlation(x) for x in sliced],
        'page': page,
        'page_size': page_size,
        'total': total,
        'notice': 'Correlation is not identity proof. Every correlation requires human review.',
    }

@router.patch('/api/v1/correlations/{correlation_id}/review')
def review_correlation(
    correlation_id: int,
    payload: CorrelationReview,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'LEGAL_REVIEWER')),
):
    q = select(IntelligenceCorrelation).where(IntelligenceCorrelation.id == correlation_id)
    if not is_root(user):
        q = q.where(IntelligenceCorrelation.institution_id == user.institution_id)
    item = db.scalar(q)
    if not item:
        raise HTTPException(404, 'Correlation not found')
    get_case(db, item.source_case_id, user)
    get_case(db, item.target_case_id, user)
    if item.created_by_id == user.id:
        raise HTTPException(403, 'Separation of duties: correlation creator cannot review the same correlation')
    item.reviewer_status = payload.reviewer_status
    item.reviewer_notes = payload.notes
    item.reviewed_by_id = user.id
    item.reviewed_at = utcnow()
    db.commit()
    audit(db, user, 'CORRELATION_REVIEWED', 'CORRELATION', item.id, payload.reviewer_status)
    return _serialize_correlation(item)

def detect_case_correlations(db: Session, case: Case, user: Principal) -> dict:
    accessible_ids = set(db.scalars(visible_cases_query(select(Case.id), user)).all())
    accounts = db.scalars(
        select(SocialAccount).where(SocialAccount.institution_id == case.institution_id, SocialAccount.case_id.in_(accessible_ids))
    ).all()
    contents = db.scalars(
        select(PublicContent).where(PublicContent.institution_id == case.institution_id, PublicContent.case_id.in_(accessible_ids))
    ).all()
    case_id = case.id
    links: list[dict] = []

    case_accounts = [a for a in accounts if a.case_id == case_id]
    case_contents = [c for c in contents if c.case_id == case_id]
    case_embedded_urls: dict[str, int] = {}
    for c in case_contents:
        for url in _URL_EXTRACT_RE.findall(c.text_excerpt or '') + json.loads(c.external_links_json or '[]'):
            case_embedded_urls[url.rstrip('/')] = c.id

    for account in accounts:
        if account.case_id == case_id:
            continue
        same = next((x for x in case_accounts if x.platform == account.platform and x.public_id == account.public_id), None)
        if same:
            links.append({
                'related_case_id': account.case_id,
                'type': 'REPEATED_PUBLIC_ACCOUNT_ID',
                'record_ids': [same.id, account.id],
                'evidence_ids': [],
                'reason': 'Exact public account identifier on the same platform',
                'confidence': 80,
                'limitations': 'Repeated public identifier only; does not establish real-world identity.',
                'reviewer_status': 'AUTO_DETECTED_PENDING_REVIEW',
                'identity_conclusion': False,
                'human_review_required': True,
            })
        elif account.impersonation_assessment == 'POTENTIAL_IMPERSONATION_REVIEW':
            imp = next((x for x in case_accounts if x.impersonation_assessment == 'POTENTIAL_IMPERSONATION_REVIEW' and x.display_name and x.display_name.casefold() == account.display_name.casefold()), None)
            if imp:
                links.append({
                    'related_case_id': account.case_id,
                    'type': 'REPEATED_IMPERSONATION_INDICATOR',
                    'record_ids': [imp.id, account.id],
                    'evidence_ids': [],
                    'reason': 'Repeated potential impersonation display name across cases',
                    'confidence': 55,
                    'limitations': 'Similar display names do not prove shared operator or coordination.',
                    'reviewer_status': 'AUTO_DETECTED_PENDING_REVIEW',
                    'identity_conclusion': False,
                    'human_review_required': True,
                })

    for content in contents:
        if content.case_id == case_id:
            continue
        same = next((x for x in case_contents if x.content_url == content.content_url), None)
        if same:
            links.append({
                'related_case_id': content.case_id,
                'type': 'REPEATED_PUBLIC_URL',
                'record_ids': [same.id, content.id],
                'evidence_ids': [],
                'reason': 'Exact repeated public content URL',
                'confidence': 85,
                'limitations': 'Repeated URL does not establish shared ownership or coordination.',
                'reviewer_status': 'AUTO_DETECTED_PENDING_REVIEW',
                'identity_conclusion': False,
                'human_review_required': True,
            })
        else:
            other_urls = _URL_EXTRACT_RE.findall(content.text_excerpt or '') + json.loads(content.external_links_json or '[]')
            for u in other_urls:
                norm = u.rstrip('/')
                if norm in case_embedded_urls:
                    links.append({
                        'related_case_id': content.case_id,
                        'type': 'REPEATED_PUBLIC_LINK',
                        'record_ids': [case_embedded_urls[norm], content.id],
                        'evidence_ids': [],
                        'reason': f'Shared external public link referenced across cases: {norm[:120]}',
                        'confidence': 65,
                        'limitations': 'Shared public links can be reposted independently by unrelated parties.',
                        'reviewer_status': 'AUTO_DETECTED_PENDING_REVIEW',
                        'identity_conclusion': False,
                        'human_review_required': True,
                    })
                    break

    # Include persisted human-managed correlations
    saved = db.scalars(
        select(IntelligenceCorrelation).where(
            IntelligenceCorrelation.institution_id == case.institution_id,
            (IntelligenceCorrelation.source_case_id == case_id) | (IntelligenceCorrelation.target_case_id == case_id),
        )
    ).all()
    persisted = [
        _serialize_correlation(x) for x in saved
        if x.source_case_id in accessible_ids and x.target_case_id in accessible_ids
    ]
    return {
        'case_id': case_id,
        'correlations': links,
        'documented_correlations': persisted,
        'limitations': 'Correlation indicates repeated public records only. It does not establish shared ownership, identity, coordination, or intent.',
    }

def _serialize_correlation(item: IntelligenceCorrelation) -> dict:
    return {
        'id': item.id,
        'source_case_id': item.source_case_id,
        'target_case_id': item.target_case_id,
        'correlation_type': item.correlation_type,
        'related_records': json.loads(item.related_records_json or '[]'),
        'evidence_ids': json.loads(item.evidence_ids_json or '[]'),
        'reason': item.reason,
        'confidence': item.confidence,
        'limitations': item.limitations,
        'reviewer_status': item.reviewer_status,
        'reviewed_by_id': item.reviewed_by_id,
        'reviewer_notes': item.reviewer_notes,
        'created_by_id': item.created_by_id,
        'created_at': item.created_at.isoformat(),
        'reviewed_at': item.reviewed_at.isoformat() if item.reviewed_at else None,
        'identity_conclusion': False,
    }
