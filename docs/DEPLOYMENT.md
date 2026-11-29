# SMTII Production Deployment Guide

## Prerequisites

- Docker 24+ and Docker Compose v2
- TLS-terminating reverse proxy or ingress (e.g., Nginx/Envoy/ALB with valid certificates)
- Secret manager / KMS (HashiCorp Vault, AWS KMS/Secrets Manager, Azure Key Vault) for environment secrets
- Optional: S3/MinIO bucket with **Object Lock** enabled for WORM evidence storage, ClamAV (`clamd`) service for full antivirus scanning

## 1. Configure Environment Secrets

Copy `.env.example` to `.env` and populate every secret with independent 48-byte random values:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Required variables for `/ready` to pass:
- `POSTGRES_PASSWORD`
- `JWT_SECRET` (min 32 chars)
- `BOOTSTRAP_TOKEN` (min 32 chars — remove or rotate after bootstrapping Root Owner)
- `ROOT_RECOVERY_TOKEN` (store offline in sealed break-glass custody)
- `MFA_ENCRYPTION_KEY` (min 32 chars)
- `EVIDENCE_ENCRYPTION_KEY` (min 32 chars)
- `CUSTODY_HMAC_KEY` (min 32 chars)
- `CHECKPOINT_HMAC_KEY` (min 32 chars)

## 2. Launch with Docker Compose

```bash
docker compose up --build -d
```

- `api` runs `alembic upgrade head` automatically on startup before launching Uvicorn on internal port `8000`.
- `web` serves the compiled React SPA via hardened Nginx on port `8080` and proxies `/api/` to `api:8000`.
- Persistent volumes: `postgres_data`, `evidence_data`, `checkpoint_data`, `backup_data`.

## 3. Initial Root Owner Bootstrap

1. Verify `GET http://localhost:8080/health-api` returns `{"status": "ok"}`.
2. Open `http://localhost:8080`, expand **One-Time Initial Bootstrap**, and create the exclusive Root Owner using `BOOTSTRAP_TOKEN`.
3. Sign in, enroll TOTP MFA, store the 10 generated recovery codes offline, and sign in again with a fresh TOTP code.
4. Create institutions and institutional staff accounts.

## 4. Database Backups & Restore Drills

PostgreSQL backup (inside `db` container or host with `pg_dump`):

```bash
docker compose exec db sh /var/backups/scripts/backup_db.sh
# or directly from host:
./deploy/scripts/backup_db.sh
```

Restore verification:

```bash
./deploy/scripts/restore_db.sh /var/backups/cdp/smtii_pg_<timestamp>.sql.gz
```

Root Owner can also trigger and SHA-256-verify snapshot backups via `POST /api/v1/system/backups` and `POST /api/v1/system/backups/{id}/verify`.

## 5. Monitoring & Observability

- Liveness: `GET /health`
- Readiness (DB + key length validation): `GET /ready`
- Extended component status: `GET /api/v1/system/health` (authenticated admin/auditor)
- Prometheus metrics: `GET /metrics`
- Structured JSON logs on stdout (`LOG_FORMAT=json`).
