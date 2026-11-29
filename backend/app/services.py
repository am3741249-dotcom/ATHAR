from __future__ import annotations
import hashlib, hmac, json, os
from datetime import datetime, timezone
from pathlib import Path
from . import config
from .analysis_engine import classify_content, run_synthetic_benchmark, ANALYSIS_VERSION
from .integrations.storage import (
    encrypt_blob as encrypt_evidence,
    decrypt_blob,
    get_storage_adapter,
    LocalEncryptedStorageAdapter,
    StoredEvidenceDescriptor,
)
from .integrations.malware_scanner import scan_evidence_bytes, MalwareScanResult

ZERO_HASH = '0' * 64
# Kept as module-level attribute so existing tests overriding `services.EVIDENCE_STORAGE_DIR` keep working!
EVIDENCE_STORAGE_DIR = config.EVIDENCE_STORAGE_DIR
CHECKPOINT_STORAGE_DIR = config.CHECKPOINT_STORAGE_DIR

def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def canonical_json_bytes(value) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, default=_json_default).encode('utf-8')

def _json_default(value):
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    raise TypeError(f'Unsupported type: {type(value).__name__}')

def custody_digest(evidence_id: int, sequence_no: int, actor_id: int, event_type: str,
                   description: str, timestamp: str, previous_hash: str) -> str:
    if not config.CUSTODY_HMAC_KEY:
        raise RuntimeError('CUSTODY_HMAC_KEY must be configured')
    payload = {
        'evidence_id': evidence_id,
        'sequence_no': sequence_no,
        'actor_id': actor_id,
        'event_type': event_type,
        'description': description,
        'timestamp': timestamp,
        'previous_hash': previous_hash,
    }
    return hmac.new(config.CUSTODY_HMAC_KEY.encode(), canonical_json_bytes(payload), hashlib.sha256).hexdigest()

def checkpoint_signature(evidence_id: int, sequence_no: int, head_hash: str, timestamp: str) -> str:
    key = config.CHECKPOINT_HMAC_KEY or config.CUSTODY_HMAC_KEY
    if not key:
        raise RuntimeError('CHECKPOINT_HMAC_KEY or CUSTODY_HMAC_KEY must be configured')
    payload = {
        'evidence_id': evidence_id,
        'sequence_no': sequence_no,
        'head_hash': head_hash,
        'timestamp': timestamp,
    }
    return hmac.new(key.encode(), canonical_json_bytes(payload), hashlib.sha256).hexdigest()

def write_external_checkpoint(evidence_id: int, sequence_no: int, head_hash: str, timestamp: str) -> tuple[str, str]:
    sig = checkpoint_signature(evidence_id, sequence_no, head_hash, timestamp)
    cp_dir = CHECKPOINT_STORAGE_DIR
    cp_dir.mkdir(parents=True, exist_ok=True)
    cp_file = cp_dir / f'evidence_{evidence_id}_checkpoints.jsonl'
    record = {
        'evidence_id': evidence_id,
        'sequence_no': sequence_no,
        'head_hash': head_hash,
        'timestamp': timestamp,
        'signature': sig,
    }
    with cp_file.open('a', encoding='utf-8') as handle:
        handle.write(json.dumps(record, sort_keys=True) + '\n')
    return sig, str(cp_file)

def read_external_checkpoints(evidence_id: int) -> list[dict]:
    cp_file = CHECKPOINT_STORAGE_DIR / f'evidence_{evidence_id}_checkpoints.jsonl'
    if not cp_file.exists():
        return []
    records = []
    for line in cp_file.read_text(encoding='utf-8').splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records

def read_evidence(path: str) -> bytes:
    if path.startswith('s3://'):
        adapter = get_storage_adapter()
        return adapter.read(path)
    return LocalEncryptedStorageAdapter(base_dir=EVIDENCE_STORAGE_DIR).read(path)

def save_evidence_with_descriptor(evidence_id: int, data: bytes) -> StoredEvidenceDescriptor:
    adapter = get_storage_adapter(base_dir=EVIDENCE_STORAGE_DIR)
    return adapter.save(evidence_id, data)

def save_evidence(evidence_id: int, data: bytes) -> str:
    return save_evidence_with_descriptor(evidence_id, data).storage_path

def verify_file(path: str, expected_hash: str) -> bool:
    try:
        actual = hashlib.sha256(read_evidence(path)).hexdigest()
        return hmac.compare_digest(actual, expected_hash)
    except Exception:
        return False

def validate_file_signature(mime: str, data: bytes) -> bool:
    signatures = {
        'image/png': data.startswith(b'\x89PNG\r\n\x1a\n'),
        'image/jpeg': data.startswith(b'\xff\xd8\xff'),
        'image/webp': len(data) >= 12 and data[:4] == b'RIFF' and data[8:12] == b'WEBP',
        'application/pdf': data.startswith(b'%PDF-'),
    }
    if mime in signatures:
        return signatures[mime]
    if mime in {'text/plain', 'text/html', 'application/json'}:
        return b'\x00' not in data[:4096]
    return False
