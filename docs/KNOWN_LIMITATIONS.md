# Known Limitations & Blocked External Dependencies

This document explicitly distinguishes implemented capabilities from capabilities that remain blocked on external credentials, services, or missing upstream source archives.

1. **Legacy Cyber Defense Platform Modules (`BLOCKED`):**
   - The supplied archive (`cyber-defense-platform-smtii-complete.zip` v0.2.0) did not contain the original platform's DFIR, SOAR, Scope Gate, Break-Glass, or Scanner source modules.
   - Typed adapter hooks and status reporting are implemented in `backend/app/integrations/platform_bridge.py`, but live integration and regression testing against those legacy modules remain `BLOCKED` until the original repository is supplied.

2. **Live Social Media Platform APIs (`BLOCKED` without authorized tokens):**
   - Modular adapters exist for Meta, Facebook, Instagram, X, TikTok, and YouTube (`backend/app/integrations/platforms.py`).
   - Without official authorized API tokens (`META_API_TOKEN`, `X_API_BEARER_TOKEN`, `TIKTOK_API_TOKEN`, `YOUTUBE_API_KEY`), all adapters operate in `MANUAL_OFFICIAL_CHANNEL` mode with structured submission packages and official reference tracking. Live API submission verification is `BLOCKED`.

3. **WORM Object Storage (`CONFIGURABLE` — local fallback is non-WORM):**
   - `S3ObjectLockStorageAdapter` supports S3/MinIO Object Lock (`COMPLIANCE`/`GOVERNANCE`) when `EVIDENCE_STORAGE_BACKEND=s3_worm`, `S3_WORM_BUCKET`, and `boto3` credentials are provisioned.
   - By default, local encrypted filesystem storage is used and explicitly reports `worm_immutable: false` in API responses, manifests, and reports.

4. **External Antivirus Daemon (`CONFIGURABLE`):**
   - Built-in heuristic pre-check (EICAR signature, disguised PE/ELF/Mach-O executables, active PDF `/JavaScript` & `/Launch` rejection) is active and tested.
   - Full signature-based enterprise AV scanning requires pointing `MALWARE_SCAN_PROVIDER=clamd` to a running ClamAV daemon or `http` AV gateway.

5. **Enterprise OIDC / SAML Live IdP Handshake (`CONFIGURABLE`):**
   - Provider configuration, SAML SP Metadata XML, signed assertion callback verification, and the strict no-Root-Owner-promotion invariant are implemented and tested locally.
   - Live JWKS/XMLDSig verification against an external corporate IdP (Okta, Entra ID, Keycloak) requires deployment credentials and network access.

6. **Docker Runtime & PostgreSQL Live Verification (`NOT_RUN` in sandboxed verification):**
   - All Python tests, Alembic fresh/upgrade migrations (SQLite), and TypeScript/Vite frontend production builds were executed and passed in this environment.
   - Live `docker compose up` and live PostgreSQL 16 execution were not run in this environment because no running PostgreSQL service or container runtime daemon was provisioned during verification.

7. **Report Legal Admissibility & PDF Arabic Font Rendering:**
   - A canonical SHA-256 report hash verifies byte integrity only; it does not establish legal authenticity or replace PKI/notarized signatures.
   - Full Arabic RTL PDF rendering uses WeasyPrint + Noto Sans Arabic (installed in `backend/Dockerfile`). Environments without WeasyPrint GTK/Pango native libraries fall back to basic ReportLab PDF while JSON and HTML exports remain full Unicode.
