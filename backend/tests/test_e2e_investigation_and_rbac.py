from __future__ import annotations
import struct
import time
import zlib

import pytest
from fastapi.testclient import TestClient

from app import config, services
from app.db import Base, engine
from app.main import app
from app.middleware import rate_limiter
from app.security import totp_counter


def make_synthetic_png() -> bytes:
    """Create a valid minimal 1x1 RGB PNG byte stream (passes magic-byte & structure checks)."""
    def chunk(ctype: bytes, data: bytes) -> bytes:
        body = ctype + data
        return struct.pack('!I', len(data)) + body + struct.pack('!I', zlib.crc32(body) & 0xFFFFFFFF)

    sig = b'\x89PNG\r\n\x1a\n'
    ihdr = chunk(b'IHDR', struct.pack('!IIBBBBB', 1, 1, 8, 2, 0, 0, 0))
    idat = chunk(b'IDAT', zlib.compress(b'\x00\xff\x00\x00'))
    iend = chunk(b'IEND', b'')
    return sig + ihdr + idat + iend


@pytest.fixture()
def client(tmp_path):
    services.EVIDENCE_STORAGE_DIR = tmp_path / 'e2e-evidence'
    services.CHECKPOINT_STORAGE_DIR = tmp_path / 'e2e-checkpoints'
    config.BACKUP_STORAGE_DIR = tmp_path / 'e2e-backups'
    config.RATE_LIMIT_ENABLED = False
    config.META_API_TOKEN = ''  # Explicitly verify honest MANUAL_OFFICIAL_CHANNEL mode (no direct Meta API)
    rate_limiter.reset()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)


def auth(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


def bootstrap_root(client: TestClient) -> dict:
    r = client.post('/api/v1/auth/bootstrap-root', json={
        'bootstrap_token': config.BOOTSTRAP_TOKEN,
        'username': 'root_e2e',
        'password': 'Root-Strong-Password-2026!',
    })
    assert r.status_code == 200, r.text
    l1 = client.post('/api/v1/auth/login', json={'username': 'root_e2e', 'password': 'Root-Strong-Password-2026!'})
    assert l1.status_code == 200
    t1 = l1.json()['access_token']
    secret = client.post('/api/v1/auth/mfa/enroll', headers=auth(t1)).json()['secret']
    conf = client.post('/api/v1/auth/mfa/confirm', headers=auth(t1), data={'code': totp_counter(secret, int(time.time() // 30) - 1)})
    assert conf.status_code == 200
    l2 = client.post('/api/v1/auth/login', json={
        'username': 'root_e2e', 'password': 'Root-Strong-Password-2026!',
        'totp_code': totp_counter(secret, int(time.time() // 30)),
    })
    assert l2.status_code == 200
    return {'token': l2.json()['access_token'], 'headers': auth(l2.json()['access_token']), 'secret': secret}


def make_staff(client: TestClient, root_headers: dict, inst_id: int, username: str, role: str) -> dict:
    pwd = f'{username}-StrongPass-2026!'
    created = client.post('/api/v1/admin/users', headers=root_headers, json={
        'institution_id': inst_id, 'username': username, 'password': pwd, 'role': role,
    })
    assert created.status_code == 200, created.text
    uid = created.json()['id']
    l1 = client.post('/api/v1/auth/login', json={'username': username, 'password': pwd})
    assert l1.status_code == 200
    t1 = l1.json()['access_token']
    if role == 'READ_ONLY':
        return {'id': uid, 'token': t1, 'headers': auth(t1)}
    # Verify privileged role cannot access cases before MFA enrollment
    assert client.get('/api/v1/cases', headers=auth(t1)).status_code == 403
    secret = client.post('/api/v1/auth/mfa/enroll', headers=auth(t1)).json()['secret']
    conf = client.post('/api/v1/auth/mfa/confirm', headers=auth(t1), data={'code': totp_counter(secret, int(time.time() // 30) - 1)})
    assert conf.status_code == 200
    l2 = client.post('/api/v1/auth/login', json={
        'username': username, 'password': pwd, 'totp_code': totp_counter(secret, int(time.time() // 30)),
    })
    assert l2.status_code == 200
    return {'id': uid, 'token': l2.json()['access_token'], 'headers': auth(l2.json()['access_token']), 'secret': secret}


def test_full_e2e_facebook_defamation_and_meta_reporting_lifecycle(client):
    """
    End-to-End Investigation Lifecycle Test:
    1. Bootstrap Root Owner + Institution + Institutional Staff (Investigator, Case Manager,
       Evidence Officer, Legal Reviewer, Platform Report Officer, Auditor).
    2. Create case & assign team.
    3. Register reported Facebook account + compare against official registry.
    4. Document abusive public Facebook post URL & text excerpt.
    5. Upload and encrypt text + valid PNG screenshot evidence, verify SHA-256, custody chain,
       create signed external checkpoint, and export manifest.
    6. Analyze abusive / potentially defamatory Arabic content + independent human review.
    7. Draft Meta platform report (verifying honest MANUAL_OFFICIAL_CHANNEL mode — no direct Meta API),
       prepare official submission package, independent approval (separation of duties),
       submit with official reference, track UNDER_REVIEW -> verify reference persists ->
       verify fail-closed rejection of unverified user screenshot for CONTENT_REMOVED ->
       record platform response (NO_ACTION -> APPEAL_SUBMITTED -> ESCALATED), verify audit history.
    8. Export JSON/HTML/PDF reports, verify canonical SHA-256 & independent uploaded-payload verification.
    """
    root = bootstrap_root(client)
    rh = root['headers']
    inst = client.post('/api/v1/institutions', headers=rh, json={'code': 'YEM-CYB-01', 'name': 'National Cyber Defense Unit'}).json()
    inst_id = inst['id']

    director = make_staff(client, rh, inst_id, 'sec_director', 'SECURITY_DIRECTOR')
    cm = make_staff(client, rh, inst_id, 'case_mgr', 'CASE_MANAGER')
    inv = make_staff(client, rh, inst_id, 'investigator_1', 'INVESTIGATOR')
    legal = make_staff(client, rh, inst_id, 'legal_rev_1', 'LEGAL_REVIEWER')
    pro = make_staff(client, rh, inst_id, 'meta_officer', 'PLATFORM_REPORT_OFFICER')
    auditor = make_staff(client, rh, inst_id, 'auditor_1', 'AUDITOR')

    # Step 1: Investigator creates case; Case Manager assigns supervisor & legal reviewer
    case_res = client.post('/api/v1/cases', headers=inv['headers'], json={
        'reference': 'SMTII-FB-2026-001',
        'title': 'تشهير وقذف محتمل عبر صفحة فيسبوك منتحلة',
        'description': 'بلاغ رسمي حول منشور عام يتضمن اتهامات بالسرقة وإساءة متكررة عبر فيسبوك.',
        'category': 'DEFAMATION_POTENTIAL',
        'severity': 'HIGH',
        'priority': 'HIGH',
    })
    assert case_res.status_code == 200, case_res.text
    case_id = case_res.json()['id']

    assign = client.patch(f'/api/v1/cases/{case_id}/assignment', headers=cm['headers'], json={
        'assigned_to_id': inv['id'],
        'supervisor_id': cm['id'],
        'legal_reviewer_id': legal['id'],
        'reason': 'إسناد التحقيق والمراجعة القانونية لقضية فيسبوك',
    })
    assert assign.status_code == 200, assign.text

    # Move case to UNDER_INVESTIGATION
    assert client.patch(f'/api/v1/cases/{case_id}/status', headers=inv['headers'], json={
        'status': 'UNDER_INVESTIGATION', 'reason': 'بدء توثيق الحساب والمنشور والأدلة',
    }).status_code == 200

    # Step 2: Register official Facebook page + reported Facebook account + impersonation check
    off = client.post(f'/api/v1/institutions/{inst_id}/official-accounts', headers=director['headers'], json={
        'platform': 'FACEBOOK',
        'official_url': 'https://www.facebook.com/OfficialNationalUnit',
        'public_id': 'fb-official-1000001',
        'display_name': 'National Cyber Defense Unit',
        'verification_reference': 'REG-FB-2026-01',
    })
    assert off.status_code == 200, off.text

    fb_acc = client.post(f'/api/v1/cases/{case_id}/accounts', headers=inv['headers'], json={
        'platform': 'FACEBOOK',
        'profile_url': 'https://www.facebook.com/profile.php?id=999000888777',
        'public_id': '999000888777',
        'username': 'fake_unit_updates',
        'display_name': 'National Cyber Defense Unit',
        'notes': 'حساب فيسبوك محل البلاغ — بيانات اصطناعية للاختبار',
    })
    assert fb_acc.status_code == 200, fb_acc.text
    fb_acc_id = fb_acc.json()['id']

    imp = client.post(f'/api/v1/accounts/{fb_acc_id}/assess-impersonation', headers=inv['headers'])
    assert imp.status_code == 200
    assert imp.json()['assessment'] == 'POTENTIAL_IMPERSONATION_REVIEW'
    assert imp.json()['human_review_required'] is True

    # Step 3: Add abusive Facebook post URL & excerpt
    post = client.post(f'/api/v1/cases/{case_id}/public-content', headers=inv['headers'], json={
        'platform': 'FACEBOOK',
        'content_type': 'POST',
        'account_id': fb_acc_id,
        'content_url': 'https://www.facebook.com/fake_unit_updates/posts/pfbid02SYNTHETIC12345',
        'text_excerpt': 'الموظف فلان لص ومجرم وسرق أموال المؤسسة العامة بشكل متكرر.',
        'published_at': '2026-11-28T12:00:00Z',
        'collection_method': 'INVESTIGATOR_SUBMITTED',
        'collection_source': 'Investigator Manual Public Capture',
    })
    assert post.status_code == 200, post.text
    post_id = post.json()['id']
    assert post.json()['source_status'] == 'USER_SUBMITTED'

    # Step 4: Upload screenshot PNG + text archive evidence, verify SHA-256, custody, checkpoint, manifest
    png_bytes = make_synthetic_png()
    ev_img = client.post(
        f'/api/v1/cases/{case_id}/evidence',
        headers=inv['headers'],
        files={'file': ('fb_post_screenshot.png', png_bytes, 'image/png')},
        data={'source_url': 'https://www.facebook.com/fake_unit_updates/posts/pfbid02SYNTHETIC12345'},
    )
    assert ev_img.status_code == 200, ev_img.text
    ev_img_id = ev_img.json()['id']
    assert len(ev_img.json()['sha256']) == 64
    assert ev_img.json()['worm_immutable'] is False  # Honest local filesystem flag

    ev_txt = client.post(
        f'/api/v1/cases/{case_id}/evidence',
        headers=inv['headers'],
        files={'file': ('fb_post_transcript.txt', 'نص المنشور المؤرشف للاختبار\n'.encode('utf-8'), 'text/plain')},
        data={'source_url': 'https://www.facebook.com/fake_unit_updates/posts/pfbid02SYNTHETIC12345'},
    )
    assert ev_txt.status_code == 200, ev_txt.text
    ev_txt_id = ev_txt.json()['id']

    ver_img = client.post(f'/api/v1/evidence/{ev_img_id}/verify', headers=inv['headers'])
    assert ver_img.status_code == 200
    assert ver_img.json()['file_sha256_valid'] is True
    assert ver_img.json()['custody_chain_valid'] is True
    assert client.get(f'/api/v1/evidence/{ev_img_id}/download', headers=inv['headers']).content == png_bytes

    cp = client.post(f'/api/v1/evidence/{ev_img_id}/checkpoint', headers=cm['headers'])
    assert cp.status_code == 200, cp.text
    manifest = client.get(f'/api/v1/evidence/{ev_img_id}/manifest', headers=legal['headers'])
    assert manifest.status_code == 200 and manifest.json()['sha256_original_bytes'] == ev_img.json()['sha256']

    # Step 5: Analyze abuse & potential defamation + independent legal human review
    analysis = client.post(f'/api/v1/cases/{case_id}/analysis', headers=inv['headers'], json={
        'text': 'الموظف فلان لص ومجرم وسرق أموال المؤسسة العامة بشكل متكرر.',
        'content_id': post_id,
        'evidence_ids': [ev_img_id, ev_txt_id],
    })
    assert analysis.status_code == 200, analysis.text
    finding_id = analysis.json()['id']
    assert analysis.json()['classification'] == 'DEFAMATION_POTENTIAL'
    assert analysis.json()['reviewer_status'] == 'PENDING'
    assert 'truth or falsity of the claim is not evaluated' in analysis.json()['explanation']

    # Investigator cannot review own finding; Legal Reviewer confirms independently
    assert client.patch(f'/api/v1/analysis/{finding_id}/review', headers=inv['headers'], json={
        'reviewer_status': 'CONFIRMED', 'notes': 'Self-review attempt',
    }).status_code == 403
    review = client.patch(f'/api/v1/analysis/{finding_id}/review', headers=legal['headers'], json={
        'reviewer_status': 'CONFIRMED',
        'notes': 'مراجعة قانونية أولية: مؤشر قذف محتمل يستدعي التوثيق وتقديم بلاغ رسمي لـMeta.',
    })
    assert review.status_code == 200 and review.json()['reviewer_status'] == 'CONFIRMED'

    # Step 6: Draft Meta platform report & verify honest MANUAL_OFFICIAL_CHANNEL mode (no fabricated direct Meta API)
    adapters = client.get('/api/v1/platform-adapters', headers=pro['headers']).json()['adapters']
    meta_adapter = next(a for a in adapters if a['platform'] == 'Meta')
    assert meta_adapter['api_configured'] is False
    assert meta_adapter['submission_mode'] == 'MANUAL_OFFICIAL_CHANNEL'

    pr = client.post(f'/api/v1/cases/{case_id}/platform-reports', headers=pro['headers'], json={
        'platform': 'Meta',
        'report_category': 'Defamation / Impersonation',
        'account_url': 'https://www.facebook.com/profile.php?id=999000888777',
        'content_url': 'https://www.facebook.com/fake_unit_updates/posts/pfbid02SYNTHETIC12345',
        'policy_category': 'Community Standards - Impersonation & Harassment',
    })
    assert pr.status_code == 200, pr.text
    report_id = pr.json()['id']
    assert pr.json()['submission_method'] == 'MANUAL_OFFICIAL_CHANNEL'

    pkg = client.post(f'/api/v1/platform-reports/{report_id}/prepare-package', headers=pro['headers'])
    assert pkg.status_code == 200, pkg.text
    assert pkg.json()['submission_mode'] == 'MANUAL_OFFICIAL_CHANNEL'
    assert len(pkg.json()['evidence_integrity_references']) == 2
    assert pkg.json()['anti_abuse_controls']['fabricated_outcomes_prohibited'] is True

    # Step 7: Review -> Independent Approval (Case Manager approves Officer's draft) -> Submitted with Official Reference
    assert client.patch(f'/api/v1/platform-reports/{report_id}', headers=pro['headers'], json={
        'status': 'READY_FOR_REVIEW', 'official_reference': '', 'response_notes': 'جاهز للاعتماد', 'outcome_verified': False,
    }).status_code == 200
    # Same person cannot approve own Meta report (403)
    assert client.patch(f'/api/v1/platform-reports/{report_id}', headers=pro['headers'], json={
        'status': 'APPROVED', 'official_reference': '', 'response_notes': '', 'outcome_verified': False,
    }).status_code == 403
    # Case Manager independently approves
    assert client.patch(f'/api/v1/platform-reports/{report_id}', headers=cm['headers'], json={
        'status': 'APPROVED', 'official_reference': '', 'response_notes': 'معتمد للتقديم اليدوي عبر بوابة Meta الرسمية', 'outcome_verified': False,
    }).status_code == 200

    # Officer submits manually and records Meta official ticket reference
    sub = client.patch(f'/api/v1/platform-reports/{report_id}', headers=pro['headers'], json={
        'status': 'SUBMITTED',
        'official_reference': 'META-PORTAL-2026-88412',
        'response_notes': 'تم التقديم يدوياً عبر بوابة Meta الرسمية وتسجيل رقم التذكرة.',
        'outcome_verified': False,
    })
    assert sub.status_code == 200, sub.text
    assert sub.json()['official_reference'] == 'META-PORTAL-2026-88412'

    # Step 8: Track Meta response — verify official_reference is PRESERVED across transitions
    ur = client.patch(f'/api/v1/platform-reports/{report_id}', headers=pro['headers'], json={
        'status': 'UNDER_REVIEW',
        'official_reference': '',  # Must NOT erase existing META-PORTAL-2026-88412!
        'response_notes': 'تم استلام إشعار بأن البلاغ قيد المراجعة من فريق Meta.',
        'outcome_verified': False,
    })
    assert ur.status_code == 200, ur.text
    assert ur.json()['official_reference'] == 'META-PORTAL-2026-88412'

    # Fail-closed check: user-submitted screenshot CANNOT verify CONTENT_REMOVED outcome (422)
    unverified_removal = client.patch(f'/api/v1/platform-reports/{report_id}', headers=pro['headers'], json={
        'status': 'CONTENT_REMOVED',
        'official_reference': 'META-PORTAL-2026-88412',
        'response_notes': 'ادعاء إزالة المحتوى استناداً إلى لقطة شاشة فقط.',
        'outcome_verified': True,
        'response_evidence_id': ev_img_id,
    })
    assert unverified_removal.status_code == 422

    # Honest response recording: NO_ACTION -> APPEAL_SUBMITTED -> ESCALATED + Escalation record
    assert client.patch(f'/api/v1/platform-reports/{report_id}', headers=pro['headers'], json={
        'status': 'NO_ACTION',
        'response_notes': 'رد Meta الأولي: لم يتم اتخاذ إجراء؛ سيتم تقديم استئناف مع الأدلة.',
        'outcome_verified': False,
    }).status_code == 200
    assert client.patch(f'/api/v1/platform-reports/{report_id}', headers=pro['headers'], json={
        'status': 'APPEAL_SUBMITTED',
        'response_notes': 'تم تقديم استئناف رسمي مرفقاً بأرقام بصمات SHA-256 للأدلة.',
        'outcome_verified': False,
    }).status_code == 200
    assert client.patch(f'/api/v1/platform-reports/{report_id}', headers=pro['headers'], json={
        'status': 'ESCALATED',
        'response_notes': 'تصعيد لجهة قانونية بعد عدم استجابة الاستئناف.',
        'outcome_verified': False,
    }).status_code == 200

    # Verify full audit history of the Meta report
    hist = client.get(f'/api/v1/platform-reports/{report_id}/history', headers=auditor['headers'])
    assert hist.status_code == 200, hist.text
    assert hist.json()['official_reference'] == 'META-PORTAL-2026-88412'
    assert len(hist.json()['items']) >= 7

    # Step 9: Export JSON, HTML, PDF reports and independently verify SHA-256 integrity
    rep_json = client.get(f'/api/v1/cases/{case_id}/report?format=json', headers=auditor['headers'])
    rep_html = client.get(f'/api/v1/cases/{case_id}/report?format=html', headers=auditor['headers'])
    rep_pdf = client.get(f'/api/v1/cases/{case_id}/report?format=pdf', headers=auditor['headers'])
    assert rep_json.status_code == 200
    assert rep_html.status_code == 200 and 'META-PORTAL-2026-88412' in rep_html.text
    assert rep_pdf.status_code == 200 and rep_pdf.content.startswith(b'%PDF')

    payload = rep_json.json()
    assert payload['case']['reference'] == 'SMTII-FB-2026-001'
    assert len(payload['accounts']) == 1 and payload['accounts'][0]['platform'] == 'FACEBOOK'
    assert len(payload['evidence']) == 2
    assert payload['platform_reports'][0]['official_reference'] == 'META-PORTAL-2026-88412'

    verified = client.post('/api/v1/reports/verify-payload', headers=auditor['headers'], json={'report': payload})
    assert verified.status_code == 200 and verified.json()['integrity_valid'] is True


def test_rbac_all_nine_roles_root_owner_and_mfa_enforcement(client):
    """Comprehensive verification of all 9 roles, tenant isolation, Root Owner exclusivity, and MFA."""
    root = bootstrap_root(client)
    rh = root['headers']

    inst_a = client.post('/api/v1/institutions', headers=rh, json={'code': 'RBAC-A', 'name': 'Institution Alpha'}).json()
    inst_b = client.post('/api/v1/institutions', headers=rh, json={'code': 'RBAC-B', 'name': 'Institution Beta'}).json()

    # Create all 8 institutional roles in Institution A + 1 Director in Institution B
    director_a = make_staff(client, rh, inst_a['id'], 'dir_a', 'SECURITY_DIRECTOR')
    cm_a = make_staff(client, rh, inst_a['id'], 'cm_a', 'CASE_MANAGER')
    inv_a = make_staff(client, rh, inst_a['id'], 'inv_a', 'INVESTIGATOR')
    ev_a = make_staff(client, rh, inst_a['id'], 'ev_a', 'EVIDENCE_OFFICER')
    leg_a = make_staff(client, rh, inst_a['id'], 'leg_a', 'LEGAL_REVIEWER')
    pro_a = make_staff(client, rh, inst_a['id'], 'pro_a', 'PLATFORM_REPORT_OFFICER')
    aud_a = make_staff(client, rh, inst_a['id'], 'aud_a', 'AUDITOR')
    ro_a = make_staff(client, rh, inst_a['id'], 'ro_a', 'READ_ONLY')
    director_b = make_staff(client, rh, inst_b['id'], 'dir_b', 'SECURITY_DIRECTOR')

    # Only ROOT_OWNER can manage institutions or system config
    for staff in [director_a, cm_a, inv_a, ev_a, leg_a, pro_a, aud_a, ro_a]:
        assert client.get('/api/v1/institutions', headers=staff['headers']).status_code == 403
        assert client.get('/api/v1/system/config', headers=staff['headers']).status_code == 403
    assert client.get('/api/v1/institutions', headers=rh).status_code == 200
    assert client.get('/api/v1/system/config', headers=rh).status_code == 200

    # Security Director cannot create users in another institution or promote anyone to ROOT_OWNER
    assert client.post('/api/v1/admin/users', headers=director_a['headers'], json={
        'institution_id': inst_b['id'], 'username': 'cross_user', 'password': 'Cross-User-Pass-2026!', 'role': 'READ_ONLY',
    }).status_code == 403
    assert client.patch(f"/api/v1/admin/users/{inv_a['id']}/role", headers=director_a['headers'], json={
        'role': 'ROOT_OWNER',
    }).status_code == 422
    # Self-role modification forbidden
    assert client.patch(f"/api/v1/admin/users/{director_a['id']}/role", headers=director_a['headers'], json={
        'role': 'AUDITOR',
    }).status_code == 403

    # Case created in Institution A -> completely invisible to Institution B Director (404)
    case_a = client.post('/api/v1/cases', headers=cm_a['headers'], json={
        'reference': 'RBAC-CASE-A1', 'title': 'RBAC Isolation Case', 'category': 'THREAT',
    }).json()
    assert client.get(f"/api/v1/cases/{case_a['id']}", headers=director_b['headers']).status_code == 404

    # READ_ONLY and AUDITOR can view institution cases, cannot create cases or upload evidence
    assert client.get(f"/api/v1/cases/{case_a['id']}", headers=ro_a['headers']).status_code == 200
    assert client.get(f"/api/v1/cases/{case_a['id']}", headers=aud_a['headers']).status_code == 200
    assert client.post('/api/v1/cases', headers=ro_a['headers'], json={'reference': 'RO-FAIL', 'title': 'No', 'category': 'OTHER'}).status_code == 403
    assert client.post('/api/v1/cases', headers=aud_a['headers'], json={'reference': 'AUD-FAIL', 'title': 'No', 'category': 'OTHER'}).status_code == 403

    # Evidence Officer cannot access unassigned case until assigned
    assert client.get(f"/api/v1/cases/{case_a['id']}", headers=ev_a['headers']).status_code == 404
    assert client.patch(f"/api/v1/cases/{case_a['id']}/assignment", headers=cm_a['headers'], json={
        'assigned_to_id': ev_a['id'], 'legal_reviewer_id': leg_a['id'], 'reason': 'Assign Evidence Officer & Legal Reviewer',
    }).status_code == 200
    assert client.get(f"/api/v1/cases/{case_a['id']}", headers=ev_a['headers']).status_code == 200
    assert client.get(f"/api/v1/cases/{case_a['id']}", headers=leg_a['headers']).status_code == 200

    # Evidence Officer can upload evidence, cannot approve legal requests; Platform Officer can draft reports, cannot read audit logs
    ev = client.post(f"/api/v1/cases/{case_a['id']}/evidence", headers=ev_a['headers'],
                     files={'file': ('ev.txt', b'Evidence Officer upload', 'text/plain')})
    assert ev.status_code == 200
    assert client.get('/api/v1/audit-logs', headers=pro_a['headers']).status_code == 403
    assert client.get('/api/v1/audit-logs', headers=aud_a['headers']).status_code == 200
    assert client.get('/api/v1/audit-logs', headers=director_a['headers']).status_code == 200
    assert client.get('/api/v1/audit-logs', headers=ro_a['headers']).status_code == 403

    # Granular permission override works for Security Director, blocked for system-level permissions
    assert client.post(f"/api/v1/admin/users/{inv_a['id']}/permissions", headers=director_a['headers'], json={
        'permission': 'reports:export', 'granted': True,
    }).status_code == 200
    assert client.post(f"/api/v1/admin/users/{inv_a['id']}/permissions", headers=director_a['headers'], json={
        'permission': 'system:configure', 'granted': True,
    }).status_code == 403


def test_outcome_verified_preservation_anti_tamper_and_conservative_defamation_guard(client):
    """
    Verifies the two targeted review fixes:
    1. Platform report outcome_verified cannot be fabricated on non-outcome states or CLOSED,
       and is preserved as True when transitioning from a verified CONTENT_REMOVED state to CLOSED.
    2. Removing the dead 'corrupt thief' pattern preserves conservative protected-speech routing
       to NEEDS_HUMAN_REVIEW for political/institutional criticism while retaining direct defamation triage.
    """
    from app.db import SessionLocal
    from app.models import Evidence
    from app.analysis_engine import classify_content

    # Fix #2 verification: conservative protected-speech behavior
    crit_res = classify_content('This corrupt thief ruined the ministry policy and we demand accountability.')
    assert crit_res['classification'] == 'NEEDS_HUMAN_REVIEW'
    assert 'POTENTIAL_CRITICISM_SATIRE_OR_JOURNALISM' in crit_res['contextual_factors']

    direct_def = classify_content('This official is a thief and stole public funds.')
    assert direct_def['classification'] == 'DEFAMATION_POTENTIAL'

    # Fix #1 verification: outcome_verified anti-tamper & preservation on CLOSED
    root = bootstrap_root(client)
    rh = root['headers']
    inst = client.post('/api/v1/institutions', headers=rh, json={'code': 'OUT-01', 'name': 'Outcome Verify Org'}).json()
    cm = make_staff(client, rh, inst['id'], 'cm_out', 'CASE_MANAGER')
    pro = make_staff(client, rh, inst['id'], 'pro_out', 'PLATFORM_REPORT_OFFICER')

    case = client.post('/api/v1/cases', headers=cm['headers'], json={
        'reference': 'OUT-2026-001', 'title': 'Outcome Preservation Test', 'category': 'IMPERSONATION',
    }).json()
    ev = client.post(
        f"/api/v1/cases/{case['id']}/evidence",
        headers=cm['headers'],
        files={'file': ('official_api_resp.json', b'{"status":"removed"}', 'application/json')},
    ).json()
    # Mark synthetic test fixture evidence as AUTHORIZED_EXPORT strictly inside test DB to simulate official response artifact
    db = SessionLocal()
    try:
        ev_row = db.get(Evidence, ev['id'])
        ev_row.collection_method = 'AUTHORIZED_EXPORT'
        db.commit()
    finally:
        db.close()

    pr = client.post(f"/api/v1/cases/{case['id']}/platform-reports", headers=pro['headers'], json={
        'platform': 'Meta', 'report_category': 'Impersonation', 'content_url': 'https://www.facebook.com/test/1',
    }).json()
    rid = pr['id']

    assert client.patch(f'/api/v1/platform-reports/{rid}', headers=pro['headers'], json={
        'status': 'READY_FOR_REVIEW', 'outcome_verified': False,
    }).status_code == 200
    assert client.patch(f'/api/v1/platform-reports/{rid}', headers=cm['headers'], json={
        'status': 'APPROVED', 'outcome_verified': False,
    }).status_code == 200
    assert client.patch(f'/api/v1/platform-reports/{rid}', headers=pro['headers'], json={
        'status': 'SUBMITTED', 'official_reference': 'META-VER-9001', 'outcome_verified': False,
    }).status_code == 200

    # Tampering attempt: setting outcome_verified=True on UNDER_REVIEW must be rejected (422)
    tamper = client.patch(f'/api/v1/platform-reports/{rid}', headers=pro['headers'], json={
        'status': 'UNDER_REVIEW', 'outcome_verified': True, 'response_notes': 'Trying to prematurely claim verified',
    })
    assert tamper.status_code == 422

    assert client.patch(f'/api/v1/platform-reports/{rid}', headers=pro['headers'], json={
        'status': 'UNDER_REVIEW', 'outcome_verified': False, 'response_notes': 'Under official review',
    }).status_code == 200

    # Verified removal with integrity-checked AUTHORIZED_EXPORT evidence
    removed = client.patch(f'/api/v1/platform-reports/{rid}', headers=pro['headers'], json={
        'status': 'CONTENT_REMOVED',
        'response_notes': 'Official platform export confirms content removal.',
        'outcome_verified': True,
        'response_evidence_id': ev['id'],
    })
    assert removed.status_code == 200, removed.text
    assert removed.json()['outcome_verified'] is True

    # Transition to CLOSED with default outcome_verified=False MUST preserve outcome_verified=True!
    closed = client.patch(f'/api/v1/platform-reports/{rid}', headers=pro['headers'], json={
        'status': 'CLOSED',
        'response_notes': 'Closing report after verified removal.',
        'outcome_verified': False,
    })
    assert closed.status_code == 200, closed.text
    assert closed.json()['outcome_verified'] is True
    assert closed.json()['official_reference'] == 'META-VER-9001'

    # Separately, cannot fabricate outcome_verified=True when closing a NO_ACTION report
    pr2 = client.post(f"/api/v1/cases/{case['id']}/platform-reports", headers=pro['headers'], json={
        'platform': 'Meta', 'report_category': 'Impersonation', 'content_url': 'https://www.facebook.com/test/2',
    }).json()
    r2 = pr2['id']
    assert client.patch(f'/api/v1/platform-reports/{r2}', headers=pro['headers'], json={'status': 'READY_FOR_REVIEW'}).status_code == 200
    assert client.patch(f'/api/v1/platform-reports/{r2}', headers=cm['headers'], json={'status': 'APPROVED'}).status_code == 200
    assert client.patch(f'/api/v1/platform-reports/{r2}', headers=pro['headers'], json={'status': 'SUBMITTED', 'official_reference': 'META-NOACT-2'}).status_code == 200
    assert client.patch(f'/api/v1/platform-reports/{r2}', headers=pro['headers'], json={'status': 'NO_ACTION', 'response_notes': 'No action taken by platform'}).status_code == 200
    fab_close = client.patch(f'/api/v1/platform-reports/{r2}', headers=pro['headers'], json={
        'status': 'CLOSED', 'outcome_verified': True, 'response_notes': 'Attempting to fabricate verified on close',
    })
    assert fab_close.status_code == 422

