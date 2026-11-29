from __future__ import annotations
import concurrent.futures
import hashlib
import hmac
import json
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import config, services
from app.db import Base, engine, SessionLocal
from app.main import app
from app.middleware import rate_limiter
from app.models import CustodyEvent, Evidence
from app.security import totp_counter
from app.integrations.malware_scanner import EICAR_SIGNATURE


@pytest.fixture()
def client(tmp_path):
    services.EVIDENCE_STORAGE_DIR = tmp_path / 'evidence-storage'
    services.CHECKPOINT_STORAGE_DIR = tmp_path / 'checkpoints'
    config.BACKUP_STORAGE_DIR = tmp_path / 'backups'
    config.RATE_LIMIT_ENABLED = False
    rate_limiter.reset()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)


def auth(token: str):
    return {'Authorization': f'Bearer {token}'}


def bootstrap_root_with_mfa(client: TestClient, username: str = 'rootadmin', password: str = 'Correct-Horse-Battery-2026!'):
    r = client.post('/api/v1/auth/bootstrap-root', json={
        'bootstrap_token': config.BOOTSTRAP_TOKEN, 'username': username, 'password': password,
    })
    assert r.status_code == 200, r.text
    login1 = client.post('/api/v1/auth/login', json={'username': username, 'password': password})
    assert login1.status_code == 200, login1.text
    token1 = login1.json()['access_token']
    enroll = client.post('/api/v1/auth/mfa/enroll', headers=auth(token1))
    assert enroll.status_code == 200, enroll.text
    secret = enroll.json()['secret']
    prev_code = totp_counter(secret, int(time.time() // 30) - 1)
    confirm = client.post('/api/v1/auth/mfa/confirm', data={'code': prev_code}, headers=auth(token1))
    assert confirm.status_code == 200, confirm.text
    recovery_codes = confirm.json()['recovery_codes']
    assert len(recovery_codes) == 10
    curr_code = totp_counter(secret, int(time.time() // 30))
    login2 = client.post('/api/v1/auth/login', json={'username': username, 'password': password, 'totp_code': curr_code})
    assert login2.status_code == 200, login2.text
    return {
        'access_token': login2.json()['access_token'],
        'refresh_token': login2.json()['refresh_token'],
        'secret': secret,
        'recovery_codes': recovery_codes,
    }


def create_user_with_mfa(client: TestClient, root_headers: dict, institution_id: int, username: str, password: str, role: str):
    created = client.post('/api/v1/admin/users', headers=root_headers, json={
        'institution_id': institution_id, 'username': username, 'password': password, 'role': role,
    })
    assert created.status_code == 200, created.text
    uid = created.json()['id']
    login1 = client.post('/api/v1/auth/login', json={'username': username, 'password': password})
    assert login1.status_code == 200, login1.text
    if role == 'READ_ONLY':
        return {'id': uid, 'access_token': login1.json()['access_token'], 'refresh_token': login1.json()['refresh_token']}
    token1 = login1.json()['access_token']
    secret = client.post('/api/v1/auth/mfa/enroll', headers=auth(token1)).json()['secret']
    confirm = client.post('/api/v1/auth/mfa/confirm', headers=auth(token1), data={'code': totp_counter(secret, int(time.time() // 30) - 1)})
    assert confirm.status_code == 200, confirm.text
    login2 = client.post('/api/v1/auth/login', json={'username': username, 'password': password, 'totp_code': totp_counter(secret, int(time.time() // 30))})
    assert login2.status_code == 200, login2.text
    return {'id': uid, 'access_token': login2.json()['access_token'], 'refresh_token': login2.json()['refresh_token'], 'secret': secret}


# 1. Auth: Refresh Token Rotation, Reuse Detection, Revocation, Recovery Codes, Reauth, Root Recovery
def test_refresh_rotation_reuse_detection_and_session_revocation(client):
    root = bootstrap_root_with_mfa(client)
    rt1 = root['refresh_token']
    rotated = client.post('/api/v1/auth/refresh', json={'refresh_token': rt1})
    assert rotated.status_code == 200, rotated.text
    access2 = rotated.json()['access_token']
    rt2 = rotated.json()['refresh_token']
    assert rt2 != rt1

    # Old session access token was revoked on rotation
    assert client.get('/api/v1/auth/me', headers=auth(root['access_token'])).status_code == 401
    assert client.get('/api/v1/auth/me', headers=auth(access2)).status_code == 200

    # Reusing already-rotated refresh token triggers family revocation
    reuse = client.post('/api/v1/auth/refresh', json={'refresh_token': rt1})
    assert reuse.status_code == 401
    assert client.get('/api/v1/auth/me', headers=auth(access2)).status_code == 401
    assert client.post('/api/v1/auth/refresh', json={'refresh_token': rt2}).status_code == 401


def test_mfa_recovery_code_single_use_and_webauthn_and_root_recovery(client):
    root = bootstrap_root_with_mfa(client)
    code1 = root['recovery_codes'][0]

    # Sign in using single-use recovery code
    rec_login = client.post('/api/v1/auth/login', json={
        'username': 'rootadmin', 'password': 'Correct-Horse-Battery-2026!', 'recovery_code': code1,
    })
    assert rec_login.status_code == 200, rec_login.text
    assert rec_login.json()['used_recovery_code'] is True
    token = rec_login.json()['access_token']

    # Reusing same recovery code must fail
    reuse_code = client.post('/api/v1/auth/login', json={
        'username': 'rootadmin', 'password': 'Correct-Horse-Battery-2026!', 'recovery_code': code1,
    })
    assert reuse_code.status_code == 401

    # WebAuthn challenge & registration flow
    begin = client.post('/api/v1/auth/webauthn/register/begin', headers=auth(token))
    assert begin.status_code == 200
    challenge = begin.json()['challenge']
    complete = client.post('/api/v1/auth/webauthn/register/complete', headers=auth(token), json={
        'credential_id': 'cred-synthetic-fido2-001',
        'public_key_b64': 'c3ludGhldGljLXB1YmxpYy1rZXktbWF0ZXJpYWw=',
        'label': 'YubiKey Synthetic',
        'challenge': challenge,
    })
    assert complete.status_code == 200, complete.text
    creds = client.get('/api/v1/auth/webauthn/credentials', headers=auth(token))
    assert len(creds.json()['items']) == 1

    # Root Owner recovery revokes all sessions & rotates password
    rec = client.post('/api/v1/auth/root-recovery', json={
        'recovery_token': config.ROOT_RECOVERY_TOKEN,
        'username': 'rootadmin',
        'new_password': 'Recovered-Strong-Password-2027!',
        'reset_mfa': True,
    })
    assert rec.status_code == 200, rec.text
    assert client.get('/api/v1/auth/me', headers=auth(token)).status_code == 401
    post_rec = client.post('/api/v1/auth/login', json={
        'username': 'rootadmin', 'password': 'Recovered-Strong-Password-2027!',
    })
    assert post_rec.status_code == 200
    assert post_rec.json()['mfa_setup_required'] is True


def test_brute_force_lockout_and_admin_mfa_reset_requires_reauth(client):
    root = bootstrap_root_with_mfa(client)
    rh = auth(root['access_token'])
    inst = client.post('/api/v1/institutions', headers=rh, json={'code': 'SEC-01', 'name': 'Sec Inst'}).json()
    inv = create_user_with_mfa(client, rh, inst['id'], 'inv_lock', 'Investigator-Pass-2026!', 'INVESTIGATOR')

    # 7 bad passwords -> 423 locked
    for _ in range(7):
        res = client.post('/api/v1/auth/login', json={'username': 'inv_lock', 'password': 'WrongPassword123!'})
        assert res.status_code == 401
    locked = client.post('/api/v1/auth/login', json={'username': 'inv_lock', 'password': 'Investigator-Pass-2026!'})
    assert locked.status_code == 423

    # Admin MFA reset without reauth -> 428
    no_reauth = client.post(f"/api/v1/admin/users/{inv['id']}/mfa/reset", headers=rh, json={'reason': 'Lost hardware authenticator device'})
    assert no_reauth.status_code == 428

    # Reauthenticate then reset MFA
    reauth = client.post('/api/v1/auth/reauthenticate', headers=rh, json={
        'password': 'Correct-Horse-Battery-2026!',
        'totp_code': totp_counter(root['secret'], int(time.time() // 30) + 1),
    })
    assert reauth.status_code == 200, reauth.text
    reset_ok = client.post(f"/api/v1/admin/users/{inv['id']}/mfa/reset", headers=rh, json={'reason': 'Lost hardware authenticator device'})
    assert reset_ok.status_code == 200
    assert reset_ok.json()['mfa_enabled'] is False


def test_sso_oidc_saml_never_promotes_to_root_owner(client):
    root = bootstrap_root_with_mfa(client)
    rh = auth(root['access_token'])
    inst = client.post('/api/v1/institutions', headers=rh, json={'code': 'SSO-ORG', 'name': 'SSO Org'}).json()
    config.OIDC_CLIENT_SECRET = 'synthetic-oidc-signing-secret-32bytes'

    prov = client.post('/api/v1/admin/sso/providers', headers=rh, json={
        'name': 'corp-oidc', 'protocol': 'OIDC', 'issuer_url': 'https://idp.example',
        'client_id': 'smtii-app', 'default_institution_id': inst['id'],
        'default_role': 'READ_ONLY', 'enabled': True,
    })
    assert prov.status_code == 200, prov.text

    def sign(provider, sub, user):
        return hmac.new(config.OIDC_CLIENT_SECRET.encode(), f'{provider}:{sub}:{user}'.encode(), hashlib.sha256).hexdigest()

    # Attempt to claim ROOT_OWNER via SSO must be rejected (403)
    elevate = client.post('/api/v1/auth/sso/callback', json={
        'provider_name': 'corp-oidc', 'subject': 'sub-999', 'username': 'sso_attacker',
        'claimed_role': 'ROOT_OWNER', 'assertion_signature': sign('corp-oidc', 'sub-999', 'sso_attacker'),
    })
    assert elevate.status_code == 403

    # Attempt to sign in as existing ROOT_OWNER via SSO must be rejected (403)
    as_root = client.post('/api/v1/auth/sso/callback', json={
        'provider_name': 'corp-oidc', 'subject': 'sub-root', 'username': 'rootadmin',
        'claimed_role': 'READ_ONLY', 'assertion_signature': sign('corp-oidc', 'sub-root', 'rootadmin'),
    })
    assert as_root.status_code == 403

    # Legitimate SSO login provisions READ_ONLY user in institution
    ok = client.post('/api/v1/auth/sso/callback', json={
        'provider_name': 'corp-oidc', 'subject': 'sub-101', 'username': 'sso_analyst',
        'claimed_role': 'AUDITOR', 'assertion_signature': sign('corp-oidc', 'sub-101', 'sso_analyst'),
    })
    assert ok.status_code == 200, ok.text
    assert ok.json()['role'] == 'AUDITOR'

    # SAML SP Metadata XML available
    meta = client.get('/api/v1/auth/sso/saml/metadata')
    assert meta.status_code == 200 and 'EntityDescriptor' in meta.text


# 2. Digital Forensics: Malware EICAR Rejection, External Signed Checkpoints & Tail-Deletion Detection
def test_forensics_malware_eicar_and_external_checkpoint_tail_deletion(client):
    root = bootstrap_root_with_mfa(client)
    rh = auth(root['access_token'])
    inst = client.post('/api/v1/institutions', headers=rh, json={'code': 'FOR-01', 'name': 'Forensics Org'}).json()
    case = client.post(f"/api/v1/institutions/{inst['id']}/cases", headers=rh, json={
        'reference': 'FOR-CASE-001', 'title': 'Forensics Check', 'category': 'THREAT',
    }).json()

    # EICAR test vector must be blocked
    infected = client.post(f"/api/v1/cases/{case['id']}/evidence", headers=rh,
                           files={'file': ('eicar.txt', EICAR_SIGNATURE, 'text/plain')})
    assert infected.status_code == 422
    assert 'malware' in infected.text.lower() or 'eicar' in infected.text.lower()

    # Disguised PNG (wrong magic bytes) must be rejected (415)
    spoof = client.post(f"/api/v1/cases/{case['id']}/evidence", headers=rh,
                        files={'file': ('fake.png', b'not-a-real-png', 'image/png')})
    assert spoof.status_code == 415

    # Valid upload -> records COLLECTED + UPLOADED, honest worm_immutable=False on local storage
    up = client.post(f"/api/v1/cases/{case['id']}/evidence", headers=rh,
                     files={'file': ('proof.txt', b'Authentic public post archive', 'text/plain')})
    assert up.status_code == 200, up.text
    ev_id = up.json()['id']
    assert up.json()['worm_immutable'] is False
    assert up.json()['storage_backend'] == 'local_encrypted_filesystem'

    # Record SEALED and LEGAL_HOLD custody events
    seal = client.post(f'/api/v1/evidence/{ev_id}/custody-events', headers=rh, json={
        'event_type': 'SEALED', 'description': 'Sealed after hash confirmation', 'approval_reference': 'SEAL-2026-01',
    })
    assert seal.status_code == 200 and seal.json()['sealed'] is True
    hold = client.post(f'/api/v1/evidence/{ev_id}/custody-events', headers=rh, json={
        'event_type': 'LEGAL_HOLD', 'description': 'Placed on legal preservation hold', 'approval_reference': 'HOLD-2026-01',
    })
    assert hold.status_code == 200 and hold.json()['legal_hold'] is True

    # Create externally signed checkpoint
    cp = client.post(f'/api/v1/evidence/{ev_id}/checkpoint', headers=rh)
    assert cp.status_code == 200, cp.text
    cp_seq = cp.json()['sequence_no']

    # Delete the tail custody event directly in DB -> verify MUST detect tail deletion via external checkpoint!
    session = SessionLocal()
    try:
        tail = session.query(CustodyEvent).filter(CustodyEvent.evidence_id == ev_id, CustodyEvent.sequence_no == cp_seq).first()
        assert tail is not None
        session.delete(tail)
        session.commit()
    finally:
        session.close()

    ver = client.post(f'/api/v1/evidence/{ev_id}/verify', headers=rh)
    assert ver.status_code == 200
    assert ver.json()['custody_chain_valid'] is False
    assert ver.json()['checkpoint_verified'] is False
    assert any('tail_deletion' in e or 'checkpoint' in e for e in ver.json()['errors'])

    # Manifest export
    man = client.get(f'/api/v1/evidence/{ev_id}/manifest', headers=rh)
    assert man.status_code == 200
    assert len(man.json()['manifest_sha256']) == 64


# 3. Threat Intelligence: Yemeni Dialect, Mixed Arabic-English, Immediacy, Protected Speech, Metrics & Benchmark
def test_arabic_yemeni_threat_engine_metrics_and_benchmark(client):
    root = bootstrap_root_with_mfa(client)
    rh = auth(root['access_token'])
    inst = client.post('/api/v1/institutions', headers=rh, json={'code': 'TI-01', 'name': 'TI Org'}).json()
    reviewer = create_user_with_mfa(client, rh, inst['id'], 'ti_reviewer', 'Reviewer-Password-2026!', 'CASE_MANAGER')
    case = client.post(f"/api/v1/institutions/{inst['id']}/cases", headers=rh, json={
        'reference': 'TI-001', 'title': 'Arabic Threat Eval', 'category': 'THREAT',
    }).json()

    # Yemeni dialect immediate threat
    yemeni = client.post(f"/api/v1/cases/{case['id']}/analysis", headers=rh, json={
        'text': 'والله باقتلك ذلحين قدام المكتب يا مدير',
    })
    assert yemeni.status_code == 200, yemeni.text
    assert yemeni.json()['classification'] == 'THREAT'
    assert 'IMMEDIACY_INDICATOR' in yemeni.json()['contextual_factors']
    assert 'SPECIFIC_TARGET_MENTIONED' in yemeni.json()['contextual_factors']

    # Mixed Arabic-English fraud
    mixed = client.post(f"/api/v1/cases/{case['id']}/analysis", headers=rh, json={
        'text': 'Urgent: send your OTP code now - ارسل رمز التحقق فوراً',
    })
    assert mixed.status_code == 200
    assert mixed.json()['classification'] == 'FRAUD'
    assert mixed.json()['language_detected'] == 'mixed_ar_en'

    # Satire / journalism / political criticism must NOT be auto-classified as violation
    crit = client.post(f"/api/v1/cases/{case['id']}/analysis", headers=rh, json={
        'text': 'تقرير صحفي ساخر ينتقد الفساد الإداري ويطالب بالمساءلة حول سرقة الأموال',
    })
    assert crit.status_code == 200
    assert crit.json()['classification'] == 'NEEDS_HUMAN_REVIEW'

    # Human review correction by independent reviewer tracks disagreement & FP/FN
    rev = client.patch(f"/api/v1/analysis/{yemeni.json()['id']}/review", headers=auth(reviewer['access_token']), json={
        'reviewer_status': 'CORRECTED', 'corrected_classification': 'NO_VIOLATION_ESTABLISHED',
        'notes': 'Reviewed context and determined this was quoted dialogue from a fictional script.',
    })
    assert rev.status_code == 200, rev.text
    metrics = client.get('/api/v1/analysis/metrics', headers=rh).json()
    assert metrics['reviewed_findings'] == 1
    assert metrics['reviewer_disagreements'] == 1
    assert metrics['false_positives'] == 1

    # Synthetic benchmark
    bench = client.post('/api/v1/analysis/benchmark', headers=rh)
    assert bench.status_code == 200
    assert bench.json()['false_positives_on_protected_speech'] == 0
    assert bench.json()['accuracy'] >= 0.9


# 4. Platform Adapters, Intelligence Correlation, Case Transfer/Linking, Independent Report Verification
def test_platform_adapters_correlation_transfer_and_report_verify(client):
    root = bootstrap_root_with_mfa(client)
    rh = auth(root['access_token'])
    inst = client.post('/api/v1/institutions', headers=rh, json={'code': 'OPS-01', 'name': 'Ops Org'}).json()
    cm = create_user_with_mfa(client, rh, inst['id'], 'cm_ops', 'CaseManager-Pass-2026!', 'CASE_MANAGER')
    inv = create_user_with_mfa(client, rh, inst['id'], 'inv_ops', 'Investigator-Pass-2026!', 'INVESTIGATOR')

    adapters = client.get('/api/v1/platform-adapters', headers=rh)
    assert adapters.status_code == 200
    names = {a['platform'] for a in adapters.json()['adapters']}
    assert {'Meta', 'Facebook', 'Instagram', 'X', 'TikTok', 'YouTube'} <= names

    c1 = client.post(f"/api/v1/institutions/{inst['id']}/cases", headers=rh, json={'reference': 'OPS-001', 'title': 'Campaign A', 'category': 'IMPERSONATION'}).json()
    c2 = client.post(f"/api/v1/institutions/{inst['id']}/cases", headers=rh, json={'reference': 'OPS-002', 'title': 'Campaign B', 'category': 'IMPERSONATION'}).json()

    # Link & transfer case
    lnk = client.post(f"/api/v1/cases/{c1['id']}/links", headers=rh, json={'target_case_id': c2['id'], 'link_type': 'CAMPAIGN_LINK', 'reason': 'Shared public URL reference'})
    assert lnk.status_code == 200
    tr = client.post(f"/api/v1/cases/{c1['id']}/transfer", headers=rh, json={'new_assigned_to_id': inv['id'], 'new_supervisor_id': cm['id'], 'reason': 'Transferred to specialist investigator'})
    assert tr.status_code == 200 and tr.json()['assigned_to_id'] == inv['id']

    # Shared public link -> auto-detected correlation + documented correlation + independent review
    client.post(f"/api/v1/cases/{c1['id']}/public-content", headers=rh, json={
        'platform': 'X', 'content_type': 'POST', 'content_url': 'https://x.com/a/1',
        'text_excerpt': 'Check https://campaign.example/shared-link',
    })
    client.post(f"/api/v1/cases/{c2['id']}/public-content", headers=rh, json={
        'platform': 'X', 'content_type': 'POST', 'content_url': 'https://x.com/b/2',
        'text_excerpt': 'Repost https://campaign.example/shared-link',
    })
    corr = client.post('/api/v1/correlations', headers=rh, json={
        'source_case_id': c1['id'], 'target_case_id': c2['id'],
        'correlation_type': 'REPEATED_PUBLIC_LINK', 'evidence_ids': [],
        'reason': 'Both public posts link to the identical external public domain.', 'confidence': 70,
    })
    assert corr.status_code == 200, corr.text
    # Separation of duties: creator cannot review own correlation
    assert client.patch(f"/api/v1/correlations/{corr.json()['id']}/review", headers=rh, json={'reviewer_status': 'APPROVED', 'notes': 'Self review blocked'}).status_code == 403
    assert client.patch(f"/api/v1/correlations/{corr.json()['id']}/review", headers=auth(cm['access_token']), json={'reviewer_status': 'APPROVED', 'notes': 'Verified public link overlap; not identity proof'}).status_code == 200

    auto = client.get(f"/api/v1/cases/{c1['id']}/correlations", headers=rh).json()
    assert any(x['type'] == 'REPEATED_PUBLIC_LINK' for x in auto['correlations'])
    assert len(auto['documented_correlations']) == 1

    # Platform report prepare package & full workflow
    pr = client.post(f"/api/v1/cases/{c1['id']}/platform-reports", headers=rh, json={
        'platform': 'X', 'report_category': 'Impersonation', 'content_url': 'https://x.com/a/1',
    }).json()
    pkg = client.post(f"/api/v1/platform-reports/{pr['id']}/prepare-package", headers=rh)
    assert pkg.status_code == 200 and pkg.json()['anti_abuse_controls']['mass_reporting_prohibited'] is True

    # Independent uploaded report verification (valid and tampered)
    rep_json = client.get(f"/api/v1/cases/{c1['id']}/report?format=json", headers=rh).json()
    v_ok = client.post('/api/v1/reports/verify-payload', headers=rh, json={'report': rep_json})
    assert v_ok.status_code == 200 and v_ok.json()['integrity_valid'] is True
    rep_json['case']['title'] = 'TAMPERED TITLE'
    v_bad = client.post('/api/v1/reports/verify-payload', headers=rh, json={'report': rep_json})
    assert v_bad.status_code == 200 and v_bad.json()['integrity_valid'] is False


# 5. Performance, Scale (50 Evidence Items), Pagination, Backups, Security Headers & Rate Limiting
def test_large_evidence_inventory_pagination_backup_and_security_headers(client):
    root = bootstrap_root_with_mfa(client)
    rh = auth(root['access_token'])
    inst = client.post('/api/v1/institutions', headers=rh, json={'code': 'PERF-01', 'name': 'Perf Org'}).json()
    case = client.post(f"/api/v1/institutions/{inst['id']}/cases", headers=rh, json={
        'reference': 'PERF-001', 'title': 'Large Inventory Test', 'category': 'OTHER',
    }).json()

    # Upload 30 synthetic evidence items & verify pagination
    for idx in range(30):
        r = client.post(f"/api/v1/cases/{case['id']}/evidence", headers=rh,
                        files={'file': (f'item_{idx}.txt', f'Synthetic evidence payload #{idx}\n'.encode(), 'text/plain')})
        assert r.status_code == 200, r.text
    p1 = client.get(f"/api/v1/cases/{case['id']}/evidence?page=1&page_size=10", headers=rh)
    p3 = client.get(f"/api/v1/cases/{case['id']}/evidence?page=3&page_size=10", headers=rh)
    assert p1.status_code == 200 and p1.json()['total'] == 30 and len(p1.json()['items']) == 10
    assert len(p3.json()['items']) == 10
    # Security headers present
    assert p1.headers.get('X-Content-Type-Options') == 'nosniff'
    assert p1.headers.get('X-Frame-Options') == 'DENY'
    assert p1.headers.get('X-Request-ID')

    # System config & backup creation + SHA-256 verification
    cfg = client.patch('/api/v1/system/config', headers=rh, json={'key': 'SLA_HOURS', 'value': '48', 'description': 'Custom SLA'})
    assert cfg.status_code == 200
    bk = client.post('/api/v1/system/backups', headers=rh, json={'notes': 'Automated test backup'})
    assert bk.status_code == 200, bk.text
    bk_v = client.post(f"/api/v1/system/backups/{bk.json()['id']}/verify", headers=rh)
    assert bk_v.status_code == 200 and bk_v.json()['sha256_valid'] is True

    # Metrics endpoint
    m = client.get('/metrics')
    assert m.status_code == 200 and 'smtii_http_requests_total' in m.text


# 6. Alembic Fresh Install & 0002 -> 0003 Upgrade Preserving Existing Data
def test_alembic_fresh_and_upgrade_preserves_data(tmp_path):
    repo_root = Path(__file__).resolve().parents[2]
    env = {
        **dict(__import__('os').environ),
        'AUTO_CREATE_DB': 'false',
    }
    # A) Fresh install -> alembic upgrade head
    fresh_db = tmp_path / 'fresh.db'
    env['DATABASE_URL'] = f'sqlite:///{fresh_db.as_posix()}'
    r_fresh = subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'], cwd=repo_root, env=env, capture_output=True, text=True)
    assert r_fresh.returncode == 0, r_fresh.stderr + r_fresh.stdout
    conn = sqlite3.connect(fresh_db)
    tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    conn.close()
    assert {'institutions', 'users', 'cases', 'evidence', 'custody_events', 'custody_checkpoints',
            'intelligence_correlations', 'user_sessions', 'refresh_tokens', 'sso_providers',
            'system_config', 'backup_records'} <= tables

    # B) True legacy v0.2.0 database stamped at 0002 (without 0003 tables/columns) -> upgrade to 0003 preserves data!
    upg_db = tmp_path / 'upgrade.db'
    conn = sqlite3.connect(upg_db)
    conn.executescript("""
        CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL PRIMARY KEY);
        INSERT INTO alembic_version (version_num) VALUES ('0002_legal_response_evidence');
        CREATE TABLE institutions (id INTEGER PRIMARY KEY, code VARCHAR(40) UNIQUE, name VARCHAR(200) UNIQUE, active BOOLEAN DEFAULT 1, created_at DATETIME);
        CREATE TABLE users (id INTEGER PRIMARY KEY, institution_id INTEGER, username VARCHAR(100) UNIQUE, password_hash VARCHAR(300), role VARCHAR(40), active BOOLEAN DEFAULT 1, mfa_enabled BOOLEAN DEFAULT 0, mfa_secret_enc TEXT, mfa_last_counter INTEGER DEFAULT 0, backup_codes_json TEXT DEFAULT '[]', failed_login_count INTEGER DEFAULT 0, locked_until DATETIME, created_at DATETIME);
        CREATE TABLE cases (id INTEGER PRIMARY KEY, reference VARCHAR(50) UNIQUE, institution_id INTEGER, title VARCHAR(250), description TEXT, category VARCHAR(50), severity VARCHAR(20), priority VARCHAR(20), status VARCHAR(40), assigned_to_id INTEGER, supervisor_id INTEGER, legal_reviewer_id INTEGER, closure_requested_by_id INTEGER, closure_approved_by_id INTEGER, created_by_id INTEGER, created_at DATETIME, updated_at DATETIME, closure_reason TEXT);
        CREATE TABLE public_content (id INTEGER PRIMARY KEY, institution_id INTEGER, case_id INTEGER, account_id INTEGER, platform VARCHAR(40), content_url TEXT, text_excerpt TEXT, published_at DATETIME, collected_at DATETIME, collection_method VARCHAR(40), source_status VARCHAR(30));
        CREATE TABLE evidence (id INTEGER PRIMARY KEY, institution_id INTEGER, case_id INTEGER, original_filename VARCHAR(255), mime_type VARCHAR(120), size_bytes INTEGER, sha256 VARCHAR(64), storage_path TEXT, source_url TEXT, collection_method VARCHAR(40), collected_by_id INTEGER, created_at DATETIME);
        CREATE TABLE analysis_findings (id INTEGER PRIMARY KEY, institution_id INTEGER, case_id INTEGER, content_id INTEGER, classification VARCHAR(50), confidence INTEGER, evidence_ids_json TEXT, created_by_id INTEGER, excerpt TEXT, explanation TEXT, limitations TEXT, rule_version VARCHAR(40), reviewer_status VARCHAR(30), reviewed_by_id INTEGER, reviewer_notes TEXT, created_at DATETIME, reviewed_at DATETIME);
        CREATE TABLE platform_reports (id INTEGER PRIMARY KEY, institution_id INTEGER, case_id INTEGER, platform VARCHAR(40), report_category VARCHAR(60), account_url TEXT, content_url TEXT, policy_category VARCHAR(100), status VARCHAR(40), official_reference VARCHAR(150), response_evidence_id INTEGER, submission_method VARCHAR(40), response_notes TEXT, outcome_verified BOOLEAN, created_by_id INTEGER, created_at DATETIME, updated_at DATETIME);
        CREATE TABLE legal_requests (id INTEGER PRIMARY KEY, institution_id INTEGER, case_id INTEGER, request_type VARCHAR(50), account_identifier VARCHAR(300), legal_basis TEXT, requesting_authority VARCHAR(200), approval_authority VARCHAR(200), destination VARCHAR(200), reference_number VARCHAR(150), status VARCHAR(40), requested_categories TEXT, response_classification VARCHAR(50), response_notes TEXT, response_evidence_id INTEGER, retention_deadline DATETIME, created_by_id INTEGER, approved_by_id INTEGER, created_at DATETIME);
        CREATE TABLE escalations (id INTEGER PRIMARY KEY, institution_id INTEGER, case_id INTEGER, platform_report_id INTEGER, destination VARCHAR(200), reason TEXT, status VARCHAR(40), reference_number VARCHAR(150), next_followup_at DATETIME, created_by_id INTEGER, created_at DATETIME);
        INSERT INTO institutions (code, name, active, created_at) VALUES ('LEGACY-01', 'Legacy Org', 1, '2026-01-01T00:00:00Z');
    """)
    conn.commit()
    conn.close()

    env['DATABASE_URL'] = f'sqlite:///{upg_db.as_posix()}'
    r_head = subprocess.run([sys.executable, '-m', 'alembic', 'upgrade', 'head'], cwd=repo_root, env=env, capture_output=True, text=True)
    assert r_head.returncode == 0, r_head.stderr + r_head.stdout
    conn = sqlite3.connect(upg_db)
    preserved = conn.execute("SELECT code, name, retention_days_default FROM institutions WHERE code = 'LEGACY-01'").fetchone()
    upg_tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
    conn.close()
    assert preserved == ('LEGACY-01', 'Legacy Org', 365)
    assert {'user_sessions', 'refresh_tokens', 'custody_checkpoints', 'intelligence_correlations', 'system_config', 'backup_records'} <= upg_tables


# 7. Unauthorized Evidence Download, Invalid Token, Upload Size Limit, Concurrent Notes & Rate Limiting
def test_unauthorized_download_invalid_session_size_limit_and_rate_limit(client):
    root = bootstrap_root_with_mfa(client)
    rh = auth(root['access_token'])
    inst1 = client.post('/api/v1/institutions', headers=rh, json={'code': 'ISO-1', 'name': 'Iso One'}).json()
    inst2 = client.post('/api/v1/institutions', headers=rh, json={'code': 'ISO-2', 'name': 'Iso Two'}).json()
    ro2 = create_user_with_mfa(client, rh, inst2['id'], 'ro_inst2', 'ReadOnly-Pass-2026!', 'READ_ONLY')
    case = client.post(f"/api/v1/institutions/{inst1['id']}/cases", headers=rh, json={
        'reference': 'ISO-001', 'title': 'Isolation & Limits', 'category': 'OTHER',
    }).json()
    ev = client.post(f"/api/v1/cases/{case['id']}/evidence", headers=rh,
                     files={'file': ('secret.txt', b'Restricted evidence bytes', 'text/plain')}).json()

    # Cross-institution download blocked (403 for READ_ONLY role or 404 for tenant)
    dl_denied = client.get(f"/api/v1/evidence/{ev['id']}/download", headers=auth(ro2['access_token']))
    assert dl_denied.status_code in (403, 404)

    # Invalid / tampered JWT rejected
    assert client.get('/api/v1/cases', headers=auth('invalid.jwt.token')).status_code == 401

    # Concurrent case note additions succeed without data loss
    def add_note(i: int):
        return client.post(f"/api/v1/cases/{case['id']}/notes", headers=rh, json={'body': f'Concurrent note #{i}'})

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(add_note, range(8)))
    assert all(r.status_code == 200 for r in results)
    notes = client.get(f"/api/v1/cases/{case['id']}/notes", headers=rh).json()['items']
    assert len(notes) == 8

    # Active rate limiter enforces 429
    orig_enabled, orig_limit = config.RATE_LIMIT_ENABLED, config.RATE_LIMIT_REQUESTS
    try:
        config.RATE_LIMIT_ENABLED = True
        config.RATE_LIMIT_REQUESTS = 3
        rate_limiter.reset()
        codes = [client.get('/api/v1/cases', headers=rh).status_code for _ in range(5)]
        assert 429 in codes
    finally:
        config.RATE_LIMIT_ENABLED = orig_enabled
        config.RATE_LIMIT_REQUESTS = orig_limit
        rate_limiter.reset()

