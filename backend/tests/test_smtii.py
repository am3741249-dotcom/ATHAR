from __future__ import annotations
import time
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.db import Base, engine
from app.security import totp_counter
import app.services as services
from app import config

@pytest.fixture()
def client(tmp_path):
    services.EVIDENCE_STORAGE_DIR = tmp_path / 'evidence-storage'
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as c:
        yield c
    Base.metadata.drop_all(bind=engine)

def auth(token: str):
    return {'Authorization': f'Bearer {token}'}

def bootstrap_and_mfa(client: TestClient):
    r = client.post('/api/v1/auth/bootstrap-root', json={
        'bootstrap_token': config.BOOTSTRAP_TOKEN, 'username': 'rootadmin',
        'password': 'Correct-Horse-Battery-2026!'
    })
    assert r.status_code == 200, r.text
    login = client.post('/api/v1/auth/login', json={
        'username': 'rootadmin', 'password': 'Correct-Horse-Battery-2026!'
    })
    assert login.status_code == 200, login.text
    token = login.json()['access_token']
    enrollment = client.post('/api/v1/auth/mfa/enroll', headers=auth(token))
    assert enrollment.status_code == 200, enrollment.text
    secret = enrollment.json()['secret']
    previous_counter = int(time.time() // 30) - 1
    code = totp_counter(secret, previous_counter)
    confirmed = client.post('/api/v1/auth/mfa/confirm', data={'code': code}, headers=auth(token))
    assert confirmed.status_code == 200, confirmed.text
    current_code = totp_counter(secret, int(time.time() // 30))
    login2 = client.post('/api/v1/auth/login', json={
        'username': 'rootadmin', 'password': 'Correct-Horse-Battery-2026!', 'totp_code': current_code
    })
    assert login2.status_code == 200, login2.text
    return login2.json()['access_token']

def test_root_owner_exclusive_bootstrap_and_mfa(client):
    token = bootstrap_and_mfa(client)
    second = client.post('/api/v1/auth/bootstrap-root', json={
        'bootstrap_token': config.BOOTSTRAP_TOKEN, 'username': 'anotherroot',
        'password': 'Another-Strong-Password-2026!'
    })
    assert second.status_code == 409
    me = client.get('/api/v1/auth/me', headers=auth(token))
    assert me.status_code == 200
    assert me.json()['role'] == 'ROOT_OWNER'
    assert me.json()['mfa_enabled'] is True

def test_tenant_isolation_case_evidence_analysis_and_report(client):
    root_token = bootstrap_and_mfa(client)
    root_headers = auth(root_token)
    inst1 = client.post('/api/v1/institutions', json={'code':'YEM-SEC-A','name':'Institution A'}, headers=root_headers)
    inst2 = client.post('/api/v1/institutions', json={'code':'YEM-SEC-B','name':'Institution B'}, headers=root_headers)
    assert inst1.status_code == 200 and inst2.status_code == 200
    case = client.post('/api/v1/institutions/1/cases', json={
        'reference':'SMTII-TEST-001','title':'Threat review','description':'Synthetic fixture',
        'category':'THREAT','severity':'HIGH','priority':'URGENT'
    }, headers=root_headers)
    assert case.status_code == 200, case.text
    case_id = case.json()['id']
    other_case = client.post('/api/v1/institutions/1/cases', headers=root_headers, json={
        'reference':'SMTII-OTHER-CASE','title':'Unrelated case','description':'Must not leak into another case report',
        'category':'OTHER','severity':'LOW','priority':'LOW'
    })
    assert other_case.status_code == 200, other_case.text
    unrelated_account = client.post(f"/api/v1/cases/{other_case.json()['id']}/accounts", headers=root_headers, json={
        'platform':'X','profile_url':'https://x.com/unrelated_case_account','public_id':'unrelated-public-id'
    })
    assert unrelated_account.status_code == 200, unrelated_account.text
    made = client.post('/api/v1/admin/users', json={
        'institution_id':2,'username':'investigator_b','password':'Investigator-Password-2026!',
        'role':'READ_ONLY'
    }, headers=root_headers)
    assert made.status_code == 200, made.text
    other_login = client.post('/api/v1/auth/login', json={
        'username':'investigator_b','password':'Investigator-Password-2026!'
    })
    other_token = other_login.json()['access_token']
    denied = client.get(f'/api/v1/cases/{case_id}', headers=auth(other_token))
    assert denied.status_code == 404

    upload = client.post(f'/api/v1/cases/{case_id}/evidence', headers=root_headers,
                         files={'file':('sample.txt', b'Synthetic evidence record\n', 'text/plain')},
                         data={'source_url':'https://public.example/post/1'})
    assert upload.status_code == 200, upload.text
    evidence_id = upload.json()['id']
    assert len(upload.json()['sha256']) == 64
    checked = client.post(f'/api/v1/evidence/{evidence_id}/verify', headers=root_headers)
    assert checked.status_code == 200, checked.text
    assert checked.json()['file_sha256_valid'] is True
    assert checked.json()['custody_chain_valid'] is True
    downloaded = client.get(f'/api/v1/evidence/{evidence_id}/download', headers=root_headers)
    assert downloaded.status_code == 200
    assert downloaded.content == b'Synthetic evidence record\n'

    # Alter one custody hash directly to prove the verifier detects tampering.
    from app.db import SessionLocal
    from app.models import CustodyEvent
    session = SessionLocal()
    try:
        event = session.query(CustodyEvent).filter(CustodyEvent.evidence_id == evidence_id).order_by(CustodyEvent.sequence_no).first()
        original_event_hash = event.event_hash
        event.event_hash = 'f' * 64
        session.commit()
    finally:
        session.close()
    tampered = client.post(f'/api/v1/evidence/{evidence_id}/verify', headers=root_headers)
    assert tampered.status_code == 200
    assert tampered.json()['custody_chain_valid'] is False

    # Restore the original hash after proving custody-event tamper detection.
    session = SessionLocal()
    try:
        event = session.query(CustodyEvent).filter(CustodyEvent.evidence_id == evidence_id).order_by(CustodyEvent.sequence_no).first()
        event.event_hash = original_event_hash
        session.commit()
    finally:
        session.close()

    # Prove modification of the encrypted evidence blob is independently detected.
    from app.models import Evidence
    session = SessionLocal()
    try:
        evidence_row = session.get(Evidence, evidence_id)
        encrypted_path = evidence_row.storage_path
    finally:
        session.close()
    encrypted_original = open(encrypted_path, 'rb').read()
    try:
        with open(encrypted_path, 'wb') as handle:
            handle.write(encrypted_original[:-1] + bytes([encrypted_original[-1] ^ 0x01]))
        file_tampered = client.post(f'/api/v1/evidence/{evidence_id}/verify', headers=root_headers)
        assert file_tampered.status_code == 200
        assert file_tampered.json()['file_sha256_valid'] is False
    finally:
        with open(encrypted_path, 'wb') as handle:
            handle.write(encrypted_original)
    restored = client.post(f'/api/v1/evidence/{evidence_id}/verify', headers=root_headers)
    assert restored.json()['file_sha256_valid'] is True
    assert restored.json()['custody_chain_valid'] is True

    finding = client.post(f'/api/v1/cases/{case_id}/analysis', headers=root_headers,
                          json={'text':'سأقتل الموظف غداً', 'evidence_ids':[evidence_id]})
    assert finding.status_code == 200, finding.text
    assert finding.json()['classification'] == 'THREAT'
    assert finding.json()['reviewer_status'] == 'PENDING'

    report = client.get(f'/api/v1/cases/{case_id}/report?format=json', headers=root_headers)
    assert report.status_code == 200
    assert 'report_integrity_hash' in report.json()
    assert not any(x['action'] == 'SOCIAL_ACCOUNT_REGISTERED' for x in report.json()['audit_events'])
    verified = client.get(f'/api/v1/reports/verify?case_id={case_id}', headers=root_headers)
    assert verified.status_code == 200, verified.text
    assert verified.json()['integrity_valid'] is True
    html_report = client.get(f'/api/v1/cases/{case_id}/report?format=html', headers=root_headers)
    pdf_report = client.get(f'/api/v1/cases/{case_id}/report?format=pdf', headers=root_headers)
    assert html_report.status_code == 200 and 'text/html' in html_report.headers.get('content-type','')
    assert pdf_report.status_code == 200 and pdf_report.content.startswith(b'%PDF')

def test_legitimate_criticism_is_not_automatically_violation(client):
    root_token = bootstrap_and_mfa(client)
    headers = auth(root_token)
    client.post('/api/v1/institutions', json={'code':'YEM-SEC-C','name':'Institution C'}, headers=headers)
    case = client.post('/api/v1/institutions/1/cases', json={
        'reference':'SMTII-TEST-002','title':'Public criticism','category':'OTHER'
    }, headers=headers)
    result = client.post(f"/api/v1/cases/{case.json()['id']}/analysis", headers=headers,
                         json={'text':'This is a corrupt and failed policy and I strongly criticize it.'})
    assert result.status_code == 200
    assert result.json()['classification'] == 'NEEDS_HUMAN_REVIEW'
    assert result.json()['reviewer_status'] == 'PENDING'

def enable_user_mfa(client: TestClient, username: str, password: str):
    initial = client.post('/api/v1/auth/login', json={'username': username, 'password': password})
    assert initial.status_code == 200, initial.text
    token = initial.json()['access_token']
    enrolled = client.post('/api/v1/auth/mfa/enroll', headers=auth(token))
    assert enrolled.status_code == 200, enrolled.text
    secret = enrolled.json()['secret']
    previous_counter = int(time.time() // 30) - 1
    code = totp_counter(secret, previous_counter)
    confirmed = client.post('/api/v1/auth/mfa/confirm', headers=auth(token), data={'code': code})
    assert confirmed.status_code == 200, confirmed.text
    current_code = totp_counter(secret, int(time.time() // 30))
    final = client.post('/api/v1/auth/login', json={
        'username': username, 'password': password, 'totp_code': current_code
    })
    assert final.status_code == 200, final.text
    return final.json()['access_token']

def test_investigator_case_level_access_and_assignment(client):
    root = auth(bootstrap_and_mfa(client))
    client.post('/api/v1/institutions', json={'code':'CASE-LEVEL','name':'Case Level Org'}, headers=root)
    case_a = client.post('/api/v1/institutions/1/cases', json={
        'reference':'CASE-LEVEL-001','title':'Assigned case','category':'OTHER'
    }, headers=root).json()
    case_b = client.post('/api/v1/institutions/1/cases', json={
        'reference':'CASE-LEVEL-002','title':'Not assigned case','category':'OTHER'
    }, headers=root).json()
    password = 'Investigator-CaseLevel-2026!'
    made = client.post('/api/v1/admin/users', headers=root, json={
        'institution_id':1,'username':'case_investigator','password':password,'role':'INVESTIGATOR'
    })
    assert made.status_code == 200, made.text
    investigator_token = enable_user_mfa(client, 'case_investigator', password)
    ih = auth(investigator_token)
    assert client.get(f"/api/v1/cases/{case_a['id']}", headers=ih).status_code == 404
    assign = client.patch(f"/api/v1/cases/{case_a['id']}/assignment", headers=root, json={
        'assigned_to_id':made.json()['id'], 'reason':'Assigned for authorized investigation'
    })
    assert assign.status_code == 200, assign.text
    case_manager = client.post('/api/v1/admin/users', headers=root, json={
        'institution_id':1,'username':'case_supervisor','password':'Supervisor-Password-2026!','role':'CASE_MANAGER'
    })
    legal_reviewer = client.post('/api/v1/admin/users', headers=root, json={
        'institution_id':1,'username':'case_legal_reviewer','password':'Legal-Password-2026!','role':'LEGAL_REVIEWER'
    })
    assert case_manager.status_code == 200 and legal_reviewer.status_code == 200
    assign_roles = client.patch(f"/api/v1/cases/{case_a['id']}/assignment", headers=root, json={
        'supervisor_id':case_manager.json()['id'], 'legal_reviewer_id':legal_reviewer.json()['id'],
        'reason':'Set supervisory and legal reviewers'
    })
    assert assign_roles.status_code == 200, assign_roles.text
    assert assign_roles.json()['assigned_to_id'] == made.json()['id']
    wrong_role = client.patch(f"/api/v1/cases/{case_a['id']}/assignment", headers=root, json={
        'legal_reviewer_id':made.json()['id'], 'reason':'Negative role mapping test'
    })
    assert wrong_role.status_code == 422
    assert client.get(f"/api/v1/cases/{case_a['id']}", headers=ih).status_code == 200
    assert client.get(f"/api/v1/cases/{case_b['id']}", headers=ih).status_code == 404
    listing = client.get('/api/v1/cases', headers=ih)
    assert listing.status_code == 200
    assert [x['id'] for x in listing.json()['items']] == [case_a['id']]
    finding = client.post(f"/api/v1/cases/{case_b['id']}/analysis", headers=root,
                          json={'text':'Synthetic content that requires human review.'})
    assert finding.status_code == 200, finding.text
    legal_password = 'Legal-Password-2026!'
    legal_token = enable_user_mfa(client, 'case_legal_reviewer', legal_password)
    out_of_scope_review = client.patch(f"/api/v1/analysis/{finding.json()['id']}/review", headers=auth(legal_token), json={
        'reviewer_status':'CONFIRMED','notes':'Attempt to review a case not assigned to this legal reviewer.'
    })
    assert out_of_scope_review.status_code == 404

def test_independent_closure_and_platform_approval_required(client):
    root = auth(bootstrap_and_mfa(client))
    client.post('/api/v1/institutions', json={'code':'APPROVAL','name':'Approval Org'}, headers=root)
    case = client.post('/api/v1/institutions/1/cases', headers=root, json={
        'reference':'APPROVAL-001','title':'Approval workflow','category':'OTHER'
    }).json()
    requested = client.post(f"/api/v1/cases/{case['id']}/closure-request", headers=root,
                            json={'reason':'Synthetic test closure request after review'})
    assert requested.status_code == 200
    self_approve = client.post(f"/api/v1/cases/{case['id']}/close-approval", headers=root)
    assert self_approve.status_code == 403

    draft = client.post(f"/api/v1/cases/{case['id']}/platform-reports", headers=root, json={
        'platform':'Meta','report_category':'Impersonation','content_url':'https://public.example/post/2'
    })
    assert draft.status_code == 200
    ready = client.patch(f"/api/v1/platform-reports/{draft.json()['id']}", headers=root, json={
        'status':'READY_FOR_REVIEW','official_reference':'','response_notes':'','outcome_verified':False
    })
    assert ready.status_code == 200
    same_person_approval = client.patch(f"/api/v1/platform-reports/{draft.json()['id']}", headers=root, json={
        'status':'APPROVED','official_reference':'','response_notes':'','outcome_verified':False
    })
    assert same_person_approval.status_code == 403

    legal = client.post(f"/api/v1/cases/{case['id']}/legal-requests", headers=root, json={
        'request_type':'PRESERVATION','account_identifier':'public-id-123',
        'legal_basis':'Synthetic legal basis used only to validate approval separation.',
        'requesting_authority':'Test Authority','destination':'Platform Legal Portal'
    })
    assert legal.status_code == 200
    self_legal_approval = client.post(f"/api/v1/legal-requests/{legal.json()['id']}/decision", headers=root, json={
        'decision':'APPROVED','approval_authority':'Root Owner','notes':'Synthetic approval test'
    })
    assert self_legal_approval.status_code == 403
    legal_reviewer_password = 'LegalReviewer-Separate-2026!'
    legal_reviewer = client.post('/api/v1/admin/users', headers=root, json={
        'institution_id':1, 'username':'legal_reviewer_separate',
        'password':legal_reviewer_password, 'role':'LEGAL_REVIEWER'
    })
    assert legal_reviewer.status_code == 200, legal_reviewer.text
    legal_headers = auth(enable_user_mfa(client, 'legal_reviewer_separate', legal_reviewer_password))
    assigned = client.patch(f"/api/v1/cases/{case['id']}/assignment", headers=root, json={
        'legal_reviewer_id':legal_reviewer.json()['id'], 'reason':'Assign independent legal reviewer'
    })
    assert assigned.status_code == 200, assigned.text
    independent_approval = client.post(f"/api/v1/legal-requests/{legal.json()['id']}/decision", headers=legal_headers, json={
        'decision':'APPROVED','approval_authority':'Independent Legal Reviewer','notes':'Synthetic independent approval test'
    })
    assert independent_approval.status_code == 200, independent_approval.text
    submitted = client.patch(f"/api/v1/legal-requests/{legal.json()['id']}", headers=legal_headers, json={
        'status':'SUBMITTED','reference_number':'AUTH-REF-0001','response_classification':'NOT_RECEIVED',
        'response_notes':'Submitted through official manual channel.'
    })
    assert submitted.status_code == 200, submitted.text
    missing_response_evidence = client.patch(f"/api/v1/legal-requests/{legal.json()['id']}", headers=legal_headers, json={
        'status':'RESPONSE_RECEIVED','reference_number':'AUTH-REF-0001','response_classification':'SUBSCRIBER_DATA',
        'response_notes':'A response was reportedly received but no attachment is linked.'
    })
    assert missing_response_evidence.status_code == 422
    response_file = client.post(f"/api/v1/cases/{case['id']}/evidence", headers=root,
        files={'file':('authority-response.txt',b'Synthetic authority response attachment','text/plain')})
    assert response_file.status_code == 200, response_file.text
    response_received = client.patch(f"/api/v1/legal-requests/{legal.json()['id']}", headers=legal_headers, json={
        'status':'RESPONSE_RECEIVED','reference_number':'AUTH-REF-0001','response_classification':'SUBSCRIBER_DATA',
        'response_notes':'Synthetic response document received and attached for legal review.',
        'response_evidence_id':response_file.json()['id']
    })
    assert response_received.status_code == 200, response_received.text

def test_official_registry_impersonation_assessment_is_not_identity_attribution(client):
    root = auth(bootstrap_and_mfa(client))
    client.post('/api/v1/institutions', json={'code':'REGISTRY','name':'Registry Org'}, headers=root)
    case = client.post('/api/v1/institutions/1/cases', headers=root, json={
        'reference':'REGISTRY-001','title':'Account registry check','category':'IMPERSONATION'
    }).json()
    official = client.post('/api/v1/institutions/1/official-accounts', headers=root, json={
        'platform':'X','official_url':'https://x.com/official_org','public_id':'official-123',
        'display_name':'Official Org','verification_reference':'Internal registry approval #A-1'
    })
    assert official.status_code == 200, official.text
    reported = client.post(f"/api/v1/cases/{case['id']}/accounts", headers=root, json={
        'platform':'X','profile_url':'https://x.com/official_org_fake','public_id':'fake-123',
        'username':'official_org_fake','display_name':'Official Org'
    })
    assert reported.status_code == 200, reported.text
    result = client.post(f"/api/v1/accounts/{reported.json()['id']}/assess-impersonation", headers=root)
    assert result.status_code == 200
    assert result.json()['assessment'] == 'POTENTIAL_IMPERSONATION_REVIEW'
    assert result.json()['human_review_required'] is True
    assert 'identity' not in result.json()
    unauthorized_source_claim = client.post(f"/api/v1/cases/{case['id']}/public-content", headers=root, json={
        'platform':'X','content_url':'https://x.com/official_org_fake/status/1',
        'text_excerpt':'Synthetic public post excerpt','collection_method':'OFFICIAL_API'
    })
    assert unauthorized_source_claim.status_code == 403
    manual_source = client.post(f"/api/v1/cases/{case['id']}/public-content", headers=root, json={
        'platform':'X','content_url':'https://x.com/official_org_fake/status/1',
        'text_excerpt':'Synthetic investigator-submitted public excerpt','collection_method':'INVESTIGATOR_SUBMITTED'
    })
    assert manual_source.status_code == 200, manual_source.text
    assert manual_source.json()['source_status'] == 'USER_SUBMITTED'


def test_privileged_actions_require_mfa_and_root_role_is_not_assignable(client):
    created = client.post('/api/v1/auth/bootstrap-root', json={
        'bootstrap_token': config.BOOTSTRAP_TOKEN,
        'username': 'root_pre_mfa',
        'password': 'Correct-Horse-Battery-2026!'
    })
    assert created.status_code == 200, created.text
    login = client.post('/api/v1/auth/login', json={
        'username': 'root_pre_mfa', 'password': 'Correct-Horse-Battery-2026!'
    })
    assert login.status_code == 200
    pre_mfa_headers = auth(login.json()['access_token'])
    forbidden = client.get('/api/v1/institutions', headers=pre_mfa_headers)
    assert forbidden.status_code == 403

    # Finish MFA enrollment, then prove ordinary user administration cannot assign Root Owner.
    enrollment = client.post('/api/v1/auth/mfa/enroll', headers=pre_mfa_headers)
    assert enrollment.status_code == 200, enrollment.text
    secret = enrollment.json()['secret']
    confirmation_counter = int(time.time() // 30) - 1
    confirmed = client.post('/api/v1/auth/mfa/confirm', headers=pre_mfa_headers,
                            data={'code': totp_counter(secret, confirmation_counter)})
    assert confirmed.status_code == 200, confirmed.text
    totp = totp_counter(secret, int(time.time() // 30))
    secure_login = client.post('/api/v1/auth/login', json={
        'username': 'root_pre_mfa', 'password': 'Correct-Horse-Battery-2026!', 'totp_code': totp
    })
    assert secure_login.status_code == 200, secure_login.text
    protected_headers = auth(secure_login.json()['access_token'])
    cannot_promote = client.post('/api/v1/admin/users', headers=protected_headers, json={
        'institution_id': 1, 'username': 'attempted_root',
        'password': 'Another-Strong-Password-2026!', 'role': 'ROOT_OWNER'
    })
    assert cannot_promote.status_code == 422
