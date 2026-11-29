# API Route Reference

OpenAPI title: **Cyber Defense Platform — SMTII** · Version: **1.0.0-rc1**

Documented paths: **88** · Operations: **105**

Swagger UI is available at `/docs` when the API runs. OpenAPI request/response schemas are authoritative.

| Method | Path | Operation |
|---|---|---|
| `GET` | `/api/v1/accounts` | List All Accounts |
| `POST` | `/api/v1/accounts/{account_id}/assess-impersonation` | Assess Impersonation |
| `GET` | `/api/v1/admin/roles` | List Roles |
| `POST` | `/api/v1/admin/sso/providers` | Configure Sso Provider |
| `GET` | `/api/v1/admin/users` | List Users |
| `POST` | `/api/v1/admin/users` | Create User |
| `PATCH` | `/api/v1/admin/users/{user_id}/active` | Set User Active |
| `POST` | `/api/v1/admin/users/{user_id}/mfa/reset` | Admin Reset User Mfa |
| `GET` | `/api/v1/admin/users/{user_id}/permissions` | Get User Permissions |
| `POST` | `/api/v1/admin/users/{user_id}/permissions` | Set User Permission |
| `PATCH` | `/api/v1/admin/users/{user_id}/role` | Update User Role |
| `POST` | `/api/v1/analysis/benchmark` | Execute Analysis Benchmark |
| `GET` | `/api/v1/analysis/metrics` | Analysis Evaluation Metrics |
| `PATCH` | `/api/v1/analysis/{finding_id}/review` | Review Analysis |
| `GET` | `/api/v1/audit-logs` | List Audit Logs |
| `POST` | `/api/v1/auth/bootstrap-root` | Bootstrap Root |
| `POST` | `/api/v1/auth/change-password` | Change Password |
| `POST` | `/api/v1/auth/login` | Login |
| `POST` | `/api/v1/auth/logout` | Logout |
| `GET` | `/api/v1/auth/me` | Me |
| `POST` | `/api/v1/auth/mfa/confirm` | Confirm Mfa |
| `POST` | `/api/v1/auth/mfa/enroll` | Enroll Mfa |
| `POST` | `/api/v1/auth/mfa/recovery-codes` | Regenerate Recovery Codes |
| `POST` | `/api/v1/auth/reauthenticate` | Reauthenticate |
| `POST` | `/api/v1/auth/refresh` | Refresh Access Token |
| `POST` | `/api/v1/auth/revoke-all` | Revoke All Sessions Endpoint |
| `POST` | `/api/v1/auth/root-recovery` | Recover Root Owner |
| `GET` | `/api/v1/auth/security-events` | Security Events |
| `GET` | `/api/v1/auth/sessions` | List My Sessions |
| `POST` | `/api/v1/auth/sessions/{session_id}/revoke` | Revoke Single Session |
| `POST` | `/api/v1/auth/sso/callback` | Sso Callback |
| `GET` | `/api/v1/auth/sso/providers` | List Sso Providers |
| `GET` | `/api/v1/auth/sso/saml/metadata` | Saml Sp Metadata |
| `GET` | `/api/v1/auth/webauthn/credentials` | List Webauthn Credentials |
| `DELETE` | `/api/v1/auth/webauthn/credentials/{credential_id}` | Delete Webauthn Credential |
| `POST` | `/api/v1/auth/webauthn/register/begin` | Webauthn Register Begin |
| `POST` | `/api/v1/auth/webauthn/register/complete` | Webauthn Register Complete |
| `GET` | `/api/v1/cases` | List Cases |
| `POST` | `/api/v1/cases` | Create Case |
| `GET` | `/api/v1/cases/{case_id}` | Case Detail |
| `GET` | `/api/v1/cases/{case_id}/accounts` | List Accounts |
| `POST` | `/api/v1/cases/{case_id}/accounts` | Add Account |
| `GET` | `/api/v1/cases/{case_id}/analysis` | List Analysis |
| `POST` | `/api/v1/cases/{case_id}/analysis` | Analyze Content |
| `PATCH` | `/api/v1/cases/{case_id}/assignment` | Assign Case |
| `POST` | `/api/v1/cases/{case_id}/close-approval` | Approve Case Closure |
| `POST` | `/api/v1/cases/{case_id}/closure-request` | Request Case Closure |
| `GET` | `/api/v1/cases/{case_id}/correlations` | Case Correlations |
| `GET` | `/api/v1/cases/{case_id}/escalations` | List Escalations |
| `POST` | `/api/v1/cases/{case_id}/escalations` | Create Escalation |
| `GET` | `/api/v1/cases/{case_id}/evidence` | List Evidence |
| `POST` | `/api/v1/cases/{case_id}/evidence` | Upload Evidence |
| `GET` | `/api/v1/cases/{case_id}/history` | Case History |
| `GET` | `/api/v1/cases/{case_id}/legal-requests` | List Legal Requests |
| `POST` | `/api/v1/cases/{case_id}/legal-requests` | Create Legal Request |
| `GET` | `/api/v1/cases/{case_id}/links` | List Case Links |
| `POST` | `/api/v1/cases/{case_id}/links` | Link Cases |
| `GET` | `/api/v1/cases/{case_id}/notes` | List Case Notes |
| `POST` | `/api/v1/cases/{case_id}/notes` | Add Case Note |
| `GET` | `/api/v1/cases/{case_id}/platform-reports` | List Platform Reports |
| `POST` | `/api/v1/cases/{case_id}/platform-reports` | Create Platform Report |
| `GET` | `/api/v1/cases/{case_id}/public-content` | List Public Content |
| `POST` | `/api/v1/cases/{case_id}/public-content` | Add Public Content |
| `GET` | `/api/v1/cases/{case_id}/report` | Export Case Report |
| `PATCH` | `/api/v1/cases/{case_id}/status` | Update Case Status |
| `GET` | `/api/v1/cases/{case_id}/timeline` | Case Timeline |
| `POST` | `/api/v1/cases/{case_id}/transfer` | Transfer Case |
| `GET` | `/api/v1/correlations` | List Correlations |
| `POST` | `/api/v1/correlations` | Create Correlation |
| `PATCH` | `/api/v1/correlations/{correlation_id}/review` | Review Correlation |
| `GET` | `/api/v1/dashboard/summary` | Dashboard Summary |
| `GET` | `/api/v1/escalations/due` | Due Escalations |
| `PATCH` | `/api/v1/escalations/{escalation_id}` | Update Escalation |
| `POST` | `/api/v1/evidence/{evidence_id}/checkpoint` | Create Custody Checkpoint |
| `GET` | `/api/v1/evidence/{evidence_id}/checkpoints` | List Custody Checkpoints |
| `GET` | `/api/v1/evidence/{evidence_id}/custody` | Get Custody |
| `POST` | `/api/v1/evidence/{evidence_id}/custody-events` | Add Custody Event Api |
| `GET` | `/api/v1/evidence/{evidence_id}/download` | Download Evidence |
| `GET` | `/api/v1/evidence/{evidence_id}/manifest` | Evidence Manifest |
| `POST` | `/api/v1/evidence/{evidence_id}/verify` | Verify Evidence |
| `GET` | `/api/v1/institutions` | List Institutions |
| `POST` | `/api/v1/institutions` | Create Institution |
| `PATCH` | `/api/v1/institutions/{institution_id}` | Update Institution |
| `POST` | `/api/v1/institutions/{institution_id}/cases` | Root Create Case |
| `GET` | `/api/v1/institutions/{institution_id}/official-accounts` | List Official Accounts |
| `POST` | `/api/v1/institutions/{institution_id}/official-accounts` | Register Official Account |
| `GET` | `/api/v1/legal-requests/retention-due` | Legal Retention Due |
| `PATCH` | `/api/v1/legal-requests/{request_id}` | Update Legal Request |
| `POST` | `/api/v1/legal-requests/{request_id}/decision` | Decide Legal Request |
| `GET` | `/api/v1/platform-adapters` | Get Platform Adapters |
| `GET` | `/api/v1/platform-reports/no-response` | No Response Platform Reports |
| `PATCH` | `/api/v1/platform-reports/{report_id}` | Update Platform Report |
| `GET` | `/api/v1/platform-reports/{report_id}/history` | Platform Report History |
| `POST` | `/api/v1/platform-reports/{report_id}/prepare-package` | Prepare Platform Submission Package |
| `GET` | `/api/v1/reports/verify` | Verify Report |
| `POST` | `/api/v1/reports/verify-payload` | Verify Uploaded Report Payload |
| `GET` | `/api/v1/system/backups` | List Backups |
| `POST` | `/api/v1/system/backups` | Create Backup |
| `POST` | `/api/v1/system/backups/{backup_id}/verify` | Verify Backup |
| `GET` | `/api/v1/system/config` | Get System Config |
| `PATCH` | `/api/v1/system/config` | Upsert System Config |
| `GET` | `/api/v1/system/health` | Extended System Health |
| `GET` | `/health` | Health |
| `GET` | `/metrics` | Prometheus Metrics |
| `GET` | `/ready` | Ready |
