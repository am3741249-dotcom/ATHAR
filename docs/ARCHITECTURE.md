# SMTII Architecture & Security Boundaries (v1.0.0-rc1)

## Runtime Components

- **Frontend (React 19 + TypeScript + Vite):** 23 role-gated investigation & governance pages with dynamic Arabic (RTL) and English (LTR) switching. Access and refresh tokens are kept strictly in component memory (never written to `localStorage`).
- **Backend API (FastAPI + SQLAlchemy 2):**
  - `app/main.py`: Core API endpoints (auth, RBAC, cases, accounts, public content, evidence, custody, analysis, platform reports, legal requests, escalations, timeline, reports, audit logs, Prometheus `/metrics`).
  - `app/routers/auth_ext.py`: Root Owner secure recovery, refresh-token rotation with family reuse detection, session revocation, privileged reauthentication, password rotation, MFA recovery codes, admin MFA reset, WebAuthn/FIDO2 challenges, security monitoring, granular permissions, OIDC/SAML SSO.
  - `app/routers/correlation.py`: Evidence-based intelligence correlation creation, automated public-record correlation detection, and human review with separation of duties.
  - `app/routers/system.py`: System configuration (`SystemConfig`), database backups & SHA-256 verification, extended health check, and platform adapter listing.
  - `app/analysis_engine.py`: Contextual Arabic (MSA, Yemeni dialect, Gulf/Levantine/Egyptian, spelling normalization, mixed Arabic-English) and English advisory classifier with protected-speech guards and synthetic benchmarking.
  - `app/integrations/`: Modular adapters for Storage (`LocalEncryptedStorageAdapter` vs `S3ObjectLockStorageAdapter`), Malware Scanning (`builtin_heuristic`, `clamd`, HTTP gateway), Social Media Platforms (Meta, Facebook, Instagram, X, TikTok, YouTube), Enterprise SSO (OIDC/SAML), and Legacy CDP Module Bridge (DFIR, SOAR, Scope Gate, Break-Glass, Scanner).
  - `app/middleware.py`: Structured JSON HTTP logging, request IDs, sliding-window rate limiting, and security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`, `Cache-Control`).
- **Database & Migrations (Alembic):** PostgreSQL 16 (production) + SQLite (dev/test). Additive migrations (`0001_initial` → `0002_legal_response_evidence` → `0003_production_candidate`); automatic downgrades are disabled to prevent evidence loss.

## Core Data Model

- `Institution` → `User` → `UserPermission`, `UserSession`, `RefreshToken`, `LoginAttempt`
- `SSOProvider`, `SystemConfig`, `BackupRecord`
- `Institution` → `Case` → `CaseLink`, `CaseNote`, `SocialAccount`, `PublicContent`, `Evidence`, `AnalysisFinding`, `PlatformReport`, `LegalRequest`, `Escalation`
- `Institution` → `OfficialAccount`, `IntelligenceCorrelation`, `AuditEvent`
- `Evidence` → `CustodyEvent` (HMAC-linked chain) → `CustodyCheckpoint` (signed external head checkpoints)

## Cryptographic Conventions

- **Passwords:** `scrypt` (`N=16384, r=8, p=1`, random 16-byte salt, 64-byte derived key).
- **Access Tokens:** Short-lived HS256 JWTs carrying `sub`, `role`, `institution_id`, `mfa`, `jti`, and `ver` (validated live against `UserSession` and `User.session_version`).
- **Refresh Tokens:** 48-byte random opaque tokens stored as SHA-256 hashes with rotation families; reuse of a rotated token revokes the entire token family and active sessions.
- **MFA:** TOTP (RFC 6238) with AES-256-GCM encrypted secrets, monotonic replay-counter protection, and 10 single-use salted SHA-256 recovery codes.
- **Evidence at Rest:** AES-256-GCM authenticated encryption with unique 96-bit random nonces per file; SHA-256 digest is computed from original plaintext bytes before encryption.
- **Chain of Custody:** Per-evidence sequential HMAC-SHA-256 over canonical JSON (`CUSTODY_HMAC_KEY` stored outside the database) plus externally persisted signed head checkpoints (`CHECKPOINT_HMAC_KEY`) enabling tail-truncation detection.
- **Report Integrity:** SHA-256 over canonical UTF-8 JSON (`report_integrity_hash` and `generated_at` excluded). A report hash verifies byte integrity only and does not independently establish legal authenticity.
