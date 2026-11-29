from __future__ import annotations
import secrets
from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import (
    User, Case, CaseNote, SocialAccount, OfficialAccount, PublicContent, Evidence,
    CustodyEvent, CustodyCheckpoint, AnalysisFinding, IntelligenceCorrelation,
    PlatformReport, LegalRequest, Escalation, AuditEvent, utcnow,
)
from .security import Principal
from .services import custody_digest, checkpoint_signature, read_external_checkpoints, verify_file, ZERO_HASH

def is_root(user: Principal) -> bool:
    return user.role == 'ROOT_OWNER'

def tenant_filter(query, model, user: Principal):
    if is_root(user):
        return query
    if user.institution_id is None:
        raise HTTPException(403, 'Institution membership required')
    return query.where(model.institution_id == user.institution_id)

def audit(db: Session, user: Principal, action: str, object_type: str, object_id: str | int, details: str = ''):
    institution_id = user.institution_id
    if institution_id is None:
        model_map = {
            'USER': User, 'CASE': Case, 'CASE_NOTE': CaseNote, 'ACCOUNT': SocialAccount,
            'OFFICIAL_ACCOUNT': OfficialAccount, 'PUBLIC_CONTENT': PublicContent,
            'EVIDENCE': Evidence, 'ANALYSIS_FINDING': AnalysisFinding,
            'CORRELATION': IntelligenceCorrelation, 'PLATFORM_REPORT': PlatformReport,
            'LEGAL_REQUEST': LegalRequest, 'ESCALATION': Escalation,
        }
        model = model_map.get(object_type)
        if model is not None:
            try:
                entity = db.get(model, int(object_id))
                institution_id = getattr(entity, 'institution_id', None) if entity else None
            except (TypeError, ValueError):
                institution_id = None
    db.add(AuditEvent(
        institution_id=institution_id,
        actor_id=user.id,
        action=action,
        object_type=object_type,
        object_id=str(object_id),
        details=details[:4000],
    ))
    db.commit()

def ensure_case_member(db: Session, case: Case, user: Principal):
    if is_root(user):
        return
    if case.institution_id != user.institution_id:
        raise HTTPException(404, 'Case not found')
    if user.role in {'INVESTIGATOR', 'EVIDENCE_OFFICER'} and user.id not in {case.created_by_id, case.assigned_to_id}:
        raise HTTPException(404, 'Case not found')
    if user.role == 'LEGAL_REVIEWER' and user.id not in {case.created_by_id, case.legal_reviewer_id}:
        raise HTTPException(404, 'Case not found')

def get_case(db: Session, case_id: int, user: Principal) -> Case:
    query = select(Case).where(Case.id == case_id)
    if not is_root(user):
        query = query.where(Case.institution_id == user.institution_id)
    case = db.scalar(query)
    if not case:
        raise HTTPException(404, 'Case not found')
    ensure_case_member(db, case, user)
    return case

def visible_cases_query(query, user: Principal):
    if is_root(user):
        return query
    query = query.where(Case.institution_id == user.institution_id)
    if user.role in {'INVESTIGATOR', 'EVIDENCE_OFFICER'}:
        query = query.where((Case.created_by_id == user.id) | (Case.assigned_to_id == user.id))
    elif user.role == 'LEGAL_REVIEWER':
        query = query.where((Case.created_by_id == user.id) | (Case.legal_reviewer_id == user.id))
    return query

def append_custody_event(db: Session, evidence: Evidence, user: Principal, event_type: str, description: str) -> CustodyEvent:
    last = db.scalar(
        select(CustodyEvent)
        .where(CustodyEvent.evidence_id == evidence.id)
        .order_by(CustodyEvent.sequence_no.desc())
        .limit(1)
    )
    seq = 1 if last is None else last.sequence_no + 1
    prev = ZERO_HASH if last is None else last.event_hash
    created = utcnow()
    timestamp = created.isoformat()
    digest = custody_digest(evidence.id, seq, user.id, event_type, description, timestamp, prev)
    ev = CustodyEvent(
        evidence_id=evidence.id,
        sequence_no=seq,
        actor_id=user.id,
        event_type=event_type,
        description=description,
        previous_hash=prev,
        event_hash=digest,
        created_at=created,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev

def custody_verification(db: Session, evidence: Evidence) -> dict:
    events = db.scalars(
        select(CustodyEvent)
        .where(CustodyEvent.evidence_id == evidence.id)
        .order_by(CustodyEvent.sequence_no.asc(), CustodyEvent.id.asc())
    ).all()
    expected_prev = ZERO_HASH
    errors: list[str] = []
    event_map: dict[int, str] = {}
    for index, ev in enumerate(events, start=1):
        if ev.sequence_no != index:
            errors.append(f'sequence_gap_or_reorder_at_{ev.id}')
        if ev.previous_hash != expected_prev:
            errors.append(f'previous_hash_mismatch_at_{ev.id}')
        ts = ev.created_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        expected = custody_digest(
            evidence.id, ev.sequence_no, ev.actor_id, ev.event_type,
            ev.description, ts.isoformat(), ev.previous_hash,
        )
        if not secrets.compare_digest(expected, ev.event_hash):
            errors.append(f'event_hash_mismatch_at_{ev.id}')
        event_map[ev.sequence_no] = ev.event_hash
        expected_prev = ev.event_hash

    # Verify against signed external checkpoints (detects tail deletion & checkpoint tampering)
    checkpoint_verified = None
    ext_checkpoints = read_external_checkpoints(evidence.id)
    db_checkpoints = db.scalars(
        select(CustodyCheckpoint)
        .where(CustodyCheckpoint.evidence_id == evidence.id)
        .order_by(CustodyCheckpoint.sequence_no.asc())
    ).all()

    if ext_checkpoints:
        checkpoint_verified = True
        for cp in ext_checkpoints:
            expected_sig = checkpoint_signature(
                cp['evidence_id'], cp['sequence_no'], cp['head_hash'], cp['timestamp']
            )
            if not secrets.compare_digest(expected_sig, cp.get('signature', '')):
                errors.append(f'invalid_external_checkpoint_signature_seq_{cp.get("sequence_no")}')
                checkpoint_verified = False
            seq_no = cp['sequence_no']
            if seq_no > len(events):
                errors.append(f'tail_deletion_detected_checkpoint_seq_{seq_no}_gt_events_{len(events)}')
                checkpoint_verified = False
            elif seq_no not in event_map or not secrets.compare_digest(event_map[seq_no], cp['head_hash']):
                errors.append(f'checkpoint_head_hash_mismatch_seq_{seq_no}')
                checkpoint_verified = False
    elif db_checkpoints:
        checkpoint_verified = True
        for cp in db_checkpoints:
            if cp.sequence_no > len(events):
                errors.append(f'tail_deletion_detected_db_checkpoint_seq_{cp.sequence_no}')
                checkpoint_verified = False
            elif cp.sequence_no not in event_map or not secrets.compare_digest(event_map[cp.sequence_no], cp.head_hash):
                errors.append(f'db_checkpoint_mismatch_seq_{cp.sequence_no}')
                checkpoint_verified = False

    file_ok = verify_file(evidence.storage_path, evidence.sha256)
    if not events:
        errors.append('missing_custody_events')
    return {
        'evidence_id': evidence.id,
        'file_sha256_valid': file_ok,
        'custody_chain_valid': len(errors) == 0,
        'checkpoint_verified': checkpoint_verified,
        'external_checkpoint_count': len(ext_checkpoints),
        'event_count': len(events),
        'head_hash': expected_prev if events else None,
        'storage_backend': evidence.storage_backend,
        'worm_immutable': bool(evidence.worm_immutable),
        'errors': errors,
    }

def get_evidence(db: Session, evidence_id: int, user: Principal) -> Evidence:
    q = select(Evidence).where(Evidence.id == evidence_id)
    if not is_root(user):
        q = q.where(Evidence.institution_id == user.institution_id)
    item = db.scalar(q)
    if not item:
        raise HTTPException(404, 'Evidence not found')
    get_case(db, item.case_id, user)
    return item

def parse_iso(value: str | None):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        raise HTTPException(422, 'Invalid ISO-8601 timestamp')
