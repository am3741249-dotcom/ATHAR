# SMTII Security Documentation (v1.0.0-rc1)

## 1. Exclusive Root Owner Governance

- Exactly one `ROOT_OWNER` can exist, enforced at the database layer via partial unique index `uq_exclusive_root_owner`.
- Created exclusively via one-time `POST /api/v1/auth/bootstrap-root` using the out-of-band `BOOTSTRAP_TOKEN`.
- No public registration route exists; ordinary user administration (`POST /api/v1/admin/users`, `PATCH /api/v1/admin/users/{id}/role`) rejects `ROOT_OWNER`.
- External identity providers (OIDC/SAML) are hard-blocked in `app/integrations/sso.py` and `app/routers/auth_ext.py` from assigning `ROOT_OWNER` or authenticating as an existing `ROOT_OWNER`.
- Emergency recovery requires out-of-band `ROOT_RECOVERY_TOKEN`, rotates the password, revokes all active sessions, optionally resets MFA, and emits an audit event.

## 2. Authentication, Sessions & MFA

- Mandatory TOTP MFA for all privileged roles (`ROOT_OWNER`, `SECURITY_DIRECTOR`, `CASE_MANAGER`, `LEGAL_REVIEWER`, `EVIDENCE_OFFICER`, `PLATFORM_REPORT_OFFICER`, `INVESTIGATOR`, `AUDITOR`).
- 10 single-use salted SHA-256 recovery codes generated at MFA confirmation and regenerable on demand.
- WebAuthn/FIDO2 challenge-response credential registration endpoints included.
- Privileged administrative operations (such as admin MFA reset) require recent reauthentication (`POST /api/v1/auth/reauthenticate` within `REAUTH_WINDOW_SECONDS`).
- Brute-force protection: sliding-window login throttling (`429`) plus 7-failure progressive account lockout (`423` for 15 minutes), tracked in `login_attempts`.
- Refresh-token rotation with reuse detection automatically invalidates the compromised session family.

## 3. Tenant & Case-Level Authorization & Separation of Duties

- Every route enforces backend RBAC, MFA verification, institution isolation, and case membership in SQL queries — never relying on frontend visibility.
- Separation of duties is strictly enforced for:
  - Case closure request vs. supervisor closure approval
  - Analysis creation vs. human review
  - Correlation documentation vs. human review
  - Platform report drafting vs. independent approval
  - Legal request drafting vs. independent legal decision
  - Admin MFA reset (cannot self-reset; cannot reset `ROOT_OWNER`)

## 4. Digital Forensics & Evidence Integrity

- Strict MIME allowlist, file magic-byte signature validation, upload size limit (`MAX_UPLOAD_BYTES`), and malware pre-scanning (ClamAV `clamd`, HTTP AV gateway, or built-in EICAR/executable/PDF-active-script pre-check).
- Original plaintext bytes are hashed (SHA-256) and encrypted via AES-256-GCM before persistence.
- Storage backend honesty: local filesystem storage explicitly reports `worm_immutable: false`. Configure `EVIDENCE_STORAGE_BACKEND=s3_worm` with an S3/MinIO Object Lock (`COMPLIANCE` or `GOVERNANCE`) bucket for WORM immutability.
- External signed custody checkpoints detect both internal tampering and tail deletion of recent custody events.

## 5. Legal, Ethical & Anti-Abuse Guardrails

- **No hacking or unauthorized collection:** Never bypasses authentication, privacy settings, access controls, CAPTCHA, or platform rate limits; no spyware, phishing, or unauthorized IP extraction.
- **No identity inference:** Analysis findings, impersonation checks, and intelligence correlations explicitly state `identity_conclusion: false` and never infer a person's real identity.
- **Protected expression:** Lawful criticism, journalism, satire, and public opinions are guarded against automatic violation labeling and routed to `NEEDS_HUMAN_REVIEW`.
- **No fabricated platform outcomes or mass reporting:** Terminal platform enforcement states fail closed unless backed by verified official-channel evidence; submission packages enforce single official submissions.
