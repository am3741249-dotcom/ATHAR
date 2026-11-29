from __future__ import annotations
import hashlib, shutil
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func
from sqlalchemy.orm import Session

from .. import config
from ..db import get_db
from ..models import SystemConfig, BackupRecord, User, Case, Evidence, AuditEvent, utcnow
from ..schemas import SystemConfigUpdate, BackupCreateRequest
from ..security import Principal, require_roles, require_recent_reauth
from ..helpers import audit
from ..integrations.storage import storage_status
from ..integrations.malware_scanner import scanner_status
from ..integrations.platforms import list_all_adapters
from ..integrations.platform_bridge import platform_integration_status

router = APIRouter(tags=['System Administration, Backups & Monitoring'])

@router.get('/api/v1/system/config')
def get_system_config(
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    rows = db.scalars(select(SystemConfig).order_by(SystemConfig.key)).all()
    return {
        'entries': [{
            'id': r.id, 'key': r.key, 'value': r.value,
            'description': r.description, 'updated_by_id': r.updated_by_id,
            'updated_at': r.updated_at.isoformat(),
        } for r in rows],
        'runtime_defaults': {
            'jwt_expire_minutes': config.JWT_EXPIRE_MINUTES,
            'refresh_token_expire_minutes': config.REFRESH_TOKEN_EXPIRE_MINUTES,
            'max_upload_bytes': config.MAX_UPLOAD_BYTES,
            'default_followup_interval_hours': config.DEFAULT_FOLLOWUP_INTERVAL_HOURS,
            'default_no_response_sla_hours': config.DEFAULT_NO_RESPONSE_SLA_HOURS,
            'rate_limit_enabled': config.RATE_LIMIT_ENABLED,
            'rate_limit_requests': config.RATE_LIMIT_REQUESTS,
            'oidc_enabled': config.OIDC_ENABLED,
            'saml_enabled': config.SAML_ENABLED,
        },
        'storage': storage_status(),
        'malware_scanner': scanner_status(),
        'platform_adapters': list_all_adapters(),
        'legacy_platform_integration': platform_integration_status(),
    }

@router.patch('/api/v1/system/config')
def upsert_system_config(
    payload: SystemConfigUpdate,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    existing = db.scalar(select(SystemConfig).where(SystemConfig.key == payload.key))
    if existing:
        existing.value = payload.value
        if payload.description:
            existing.description = payload.description
        existing.updated_by_id = user.id
        existing.updated_at = utcnow()
        row = existing
    else:
        row = SystemConfig(
            key=payload.key, value=payload.value,
            description=payload.description, updated_by_id=user.id,
        )
        db.add(row)
    db.commit()
    db.refresh(row)
    audit(db, user, 'SYSTEM_CONFIG_UPDATED', 'SYSTEM_CONFIG', row.id, f'{row.key}={row.value[:120]}')
    return {'id': row.id, 'key': row.key, 'value': row.value, 'description': row.description}

@router.post('/api/v1/system/backups')
def create_backup(
    payload: BackupCreateRequest,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    backup_dir = config.BACKUP_STORAGE_DIR
    backup_dir.mkdir(parents=True, exist_ok=True)
    ts = utcnow().strftime('%Y%m%dT%H%M%SZ')
    if config.DATABASE_URL.startswith('sqlite:///'):
        db_path = Path(config.DATABASE_URL.replace('sqlite:///', '', 1)).resolve()
        if not db_path.exists():
            raise HTTPException(500, 'SQLite database file not found for snapshot')
        dest = backup_dir / f'smtii_sqlite_backup_{ts}.db'
        shutil.copy2(db_path, dest)
        raw = dest.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        size = len(raw)
        btype = 'SQLITE_SNAPSHOT'
    else:
        dest = backup_dir / f'smtii_pg_backup_manifest_{ts}.txt'
        content = f'PostgreSQL logical backup trigger manifest created at {ts}. Execute deploy/scripts/backup_db.sh against PostgreSQL.\n'.encode('utf-8')
        dest.write_bytes(content)
        digest = hashlib.sha256(content).hexdigest()
        size = len(content)
        btype = 'POSTGRES_MANIFEST'

    record = BackupRecord(
        filename=dest.name,
        backup_type=btype,
        size_bytes=size,
        sha256=digest,
        notes=payload.notes,
        created_by_id=user.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    audit(db, user, 'DATABASE_BACKUP_CREATED', 'BACKUP', record.id, f'{record.filename}:{record.sha256[:16]}')
    return {
        'id': record.id, 'filename': record.filename, 'backup_type': record.backup_type,
        'size_bytes': record.size_bytes, 'sha256': record.sha256,
        'created_at': record.created_at.isoformat(),
    }

@router.get('/api/v1/system/backups')
def list_backups(
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    rows = db.scalars(select(BackupRecord).order_by(BackupRecord.created_at.desc()).limit(100)).all()
    return {
        'items': [{
            'id': r.id, 'filename': r.filename, 'backup_type': r.backup_type,
            'size_bytes': r.size_bytes, 'sha256': r.sha256,
            'notes': r.notes, 'created_at': r.created_at.isoformat(),
        } for r in rows]
    }

@router.post('/api/v1/system/backups/{backup_id}/verify')
def verify_backup(
    backup_id: int,
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER')),
):
    rec = db.get(BackupRecord, backup_id)
    if not rec:
        raise HTTPException(404, 'Backup record not found')
    path = config.BACKUP_STORAGE_DIR / rec.filename
    if not path.exists():
        return {'backup_id': rec.id, 'exists': False, 'sha256_valid': False}
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    valid = actual == rec.sha256
    audit(db, user, 'DATABASE_BACKUP_VERIFIED', 'BACKUP', rec.id, 'PASS' if valid else 'FAIL')
    return {'backup_id': rec.id, 'filename': rec.filename, 'exists': True, 'sha256_valid': valid, 'sha256': actual}

@router.get('/api/v1/system/health')
def extended_system_health(
    db: Session = Depends(get_db),
    user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'AUDITOR')),
):
    db_ok = True
    try:
        db.execute(select(1))
    except Exception:
        db_ok = False
    return {
        'status': 'healthy' if db_ok else 'degraded',
        'database_ok': db_ok,
        'storage': storage_status(),
        'malware_scanner': scanner_status(),
        'platform_adapters_count': len(list_all_adapters()),
        'legacy_integration': platform_integration_status(),
        'counts': {
            'users': db.scalar(select(func.count()).select_from(User)) or 0,
            'cases': db.scalar(select(func.count()).select_from(Case)) or 0,
            'evidence': db.scalar(select(func.count()).select_from(Evidence)) or 0,
            'audit_events': db.scalar(select(func.count()).select_from(AuditEvent)) or 0,
        },
    }

@router.get('/api/v1/platform-adapters')
def get_platform_adapters(user: Principal = Depends(require_roles('ROOT_OWNER', 'SECURITY_DIRECTOR', 'CASE_MANAGER', 'PLATFORM_REPORT_OFFICER', 'LEGAL_REVIEWER', 'AUDITOR'))):
    return {'adapters': list_all_adapters()}
