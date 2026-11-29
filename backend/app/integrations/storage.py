from __future__ import annotations
import hashlib, os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .. import config

@dataclass
class StoredEvidenceDescriptor:
    storage_path: str
    storage_backend: str
    worm_immutable: bool
    note: str

def _evidence_key() -> bytes:
    if not config.EVIDENCE_ENCRYPTION_KEY:
        raise RuntimeError('EVIDENCE_ENCRYPTION_KEY must be configured')
    return hashlib.sha256(config.EVIDENCE_ENCRYPTION_KEY.encode()).digest()

def encrypt_blob(data: bytes) -> bytes:
    nonce = os.urandom(12)
    return nonce + AESGCM(_evidence_key()).encrypt(nonce, data, b'cdp:evidence:v1')

def decrypt_blob(raw: bytes) -> bytes:
    if len(raw) < 29:
        raise ValueError('Encrypted evidence blob is truncated')
    return AESGCM(_evidence_key()).decrypt(raw[:12], raw[12:], b'cdp:evidence:v1')

class LocalEncryptedStorageAdapter:
    """
    Encrypted local filesystem storage.
    IMPORTANT: Ordinary local filesystem storage is NOT WORM-immutable.
    This adapter explicitly reports worm_immutable=False.
    """
    backend_name = 'local_encrypted_filesystem'
    worm_immutable = False

    def __init__(self, base_dir: Path | None = None):
        self.base_dir = base_dir

    def _dir(self) -> Path:
        return self.base_dir or config.EVIDENCE_STORAGE_DIR

    def save(self, evidence_id: int, plaintext: bytes) -> StoredEvidenceDescriptor:
        root = self._dir()
        root.mkdir(parents=True, exist_ok=True)
        target_dir = root / str(evidence_id)
        target_dir.mkdir(mode=0o700, parents=True, exist_ok=False)
        path = target_dir / 'original.enc'
        with path.open('xb') as handle:
            handle.write(encrypt_blob(plaintext))
        try:
            path.chmod(0o600)
        except OSError:
            pass
        return StoredEvidenceDescriptor(
            storage_path=str(path),
            storage_backend=self.backend_name,
            worm_immutable=False,
            note='Stored encrypted with AES-256-GCM on local filesystem. Local storage is NOT WORM-immutable.',
        )

    def read(self, storage_path: str) -> bytes:
        raw = Path(storage_path).read_bytes()
        return decrypt_blob(raw)

class S3ObjectLockStorageAdapter:
    """
    WORM-compatible S3 / MinIO Object Lock storage adapter.
    Requires S3_WORM_BUCKET, boto3, and configured AWS/MinIO credentials with Object Lock enabled on the bucket.
    """
    backend_name = 's3_object_lock_worm'
    worm_immutable = True

    def is_configured(self) -> bool:
        return bool(config.S3_WORM_BUCKET)

    def _client(self):
        try:
            import boto3  # type: ignore
        except ImportError as exc:
            raise RuntimeError('boto3 is required for S3 Object Lock WORM storage') from exc
        kwargs = {'region_name': config.S3_WORM_REGION}
        if config.S3_WORM_ENDPOINT_URL:
            kwargs['endpoint_url'] = config.S3_WORM_ENDPOINT_URL
        return boto3.client('s3', **kwargs)

    def save(self, evidence_id: int, plaintext: bytes) -> StoredEvidenceDescriptor:
        if not self.is_configured():
            raise RuntimeError('S3_WORM_BUCKET is not configured')
        client = self._client()
        key = f'evidence/{evidence_id}/original.enc'
        ciphertext = encrypt_blob(plaintext)
        retain_until = datetime.now(timezone.utc) + timedelta(days=config.S3_WORM_RETENTION_DAYS)
        client.put_object(
            Bucket=config.S3_WORM_BUCKET,
            Key=key,
            Body=ciphertext,
            ObjectLockMode=config.S3_WORM_RETENTION_MODE,
            ObjectLockRetainUntilDate=retain_until,
        )
        return StoredEvidenceDescriptor(
            storage_path=f's3://{config.S3_WORM_BUCKET}/{key}',
            storage_backend=self.backend_name,
            worm_immutable=True,
            note=f'Stored with S3 Object Lock ({config.S3_WORM_RETENTION_MODE}) until {retain_until.isoformat()}.',
        )

    def read(self, storage_path: str) -> bytes:
        if not storage_path.startswith('s3://'):
            raise ValueError('Invalid S3 storage path')
        without_scheme = storage_path[5:]
        bucket, key = without_scheme.split('/', 1)
        client = self._client()
        resp = client.get_object(Bucket=bucket, Key=key)
        return decrypt_blob(resp['Body'].read())

def get_storage_adapter(base_dir: Path | None = None):
    if config.EVIDENCE_STORAGE_BACKEND == 's3_worm' and config.S3_WORM_BUCKET:
        return S3ObjectLockStorageAdapter()
    return LocalEncryptedStorageAdapter(base_dir=base_dir)

def storage_status() -> dict:
    s3 = S3ObjectLockStorageAdapter()
    active_worm = config.EVIDENCE_STORAGE_BACKEND == 's3_worm' and s3.is_configured()
    return {
        'configured_backend': config.EVIDENCE_STORAGE_BACKEND,
        'worm_immutable_active': active_worm,
        's3_worm_bucket_configured': s3.is_configured(),
        'honesty_notice': (
            'Active backend is WORM S3 Object Lock.' if active_worm
            else 'Active backend is local encrypted filesystem, which is NOT WORM-immutable.'
        ),
    }
