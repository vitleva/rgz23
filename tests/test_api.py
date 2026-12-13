from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.db import engine
from app.main import app
from scripts.create_schema import main as create_schema

PREFIX = '/api/v1/theses'


@pytest.fixture(scope='session', autouse=True)
def schema():
    create_schema()


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def headers(role):
    return {'X-Role': role, 'X-Actor': 'TestActor'}


def new(client):
    response = client.post(PREFIX, headers=headers('student'), json={
        'title': 'Учёт ВКР', 'student_name': 'Test Student',
        'group_name': 'TEST-' + uuid4().hex[:8], 'supervisor_name': 'Supervisor',
        'reviewer_name': 'Reviewer', 'document_url': 'https://example.org/vkr.pdf',
    })
    assert response.status_code == 201, response.text
    return response.json()


def act(client, uid, action, role, **data):
    return client.post(f'{PREFIX}/{uid}/actions/{action}', headers=headers(role), json=data)


def ok(client, uid, action, role, status, **data):
    response = act(client, uid, action, role, **data)
    assert response.status_code == 200, response.text
    assert response.json()['status'] == status
    return response.json()


def checks(client):
    uid = new(client)['id']
    ok(client, uid, 'submit', 'student', 'supervisor_review')
    ok(client, uid, 'record_supervisor', 'supervisor', 'supervisor_checked', supervisor_approved=True)
    ok(client, uid, 'start_checks', 'system', 'checks')
    return uid


def test_create_and_history(client):
    thesis = new(client)
    assert thesis['status'] == 'draft'
    assert thesis['number'].startswith('VKR-')
    uid = thesis['id']
    assert client.get(f'{PREFIX}/{uid}').json()['id'] == uid
    rows = client.get(f'{PREFIX}/{uid}/history').json()
    assert len(rows) == 1 and rows[0]['from_status'] is None
    assert rows[0]['action'] == 'create' and rows[0]['to_status'] == 'draft'


@pytest.mark.parametrize('reverse', [False, True])
def test_success_both_branch_orders(client, reverse):
    uid = checks(client)
    norm = ('record_norm', 'norm_controller', {'norm_passed': True})
    review = ('record_review', 'reviewer', {'review_positive': True})
    branches = [review, norm] if reverse else [norm, review]
    for i, (action, role, data) in enumerate(branches):
        ok(client, uid, action, role, 'checks' if i == 0 else 'checks_done', **data)
    ok(client, uid, 'admit', 'system', 'admitted')
    assert client.get(f'{PREFIX}/{uid}/actions', headers=headers('system')).json() == {'actions': []}
    rows = client.get(f'{PREFIX}/{uid}/history').json()
    assert len(rows) == 7
    assert rows[4]['from_status'] == rows[4]['to_status'] == 'checks'


def test_rework_and_resubmit(client):
    uid = new(client)['id']
    ok(client, uid, 'submit', 'student', 'supervisor_review')
    ok(client, uid, 'record_supervisor', 'supervisor', 'supervisor_checked', supervisor_approved=False)
    ok(client, uid, 'return_for_revision', 'system', 'revision')
    result = ok(client, uid, 'submit', 'student', 'supervisor_review', title='Новая версия')
    assert result['title'] == 'Новая версия' and result['supervisor_approved'] is None


def test_expire(client):
    uid = new(client)['id']
    ok(client, uid, 'submit', 'student', 'supervisor_review')
    ok(client, uid, 'record_supervisor', 'supervisor', 'supervisor_checked', supervisor_approved=False)
    ok(client, uid, 'return_for_revision', 'system', 'revision')
    ok(client, uid, 'expire', 'system', 'expired')
    assert act(client, uid, 'submit', 'student').status_code == 409


@pytest.mark.parametrize('norm,review', [(False, True), (True, False), (False, False)])
def test_reject(client, norm, review):
    uid = checks(client)
    ok(client, uid, 'record_norm', 'norm_controller', 'checks', norm_passed=norm)
    ok(client, uid, 'record_review', 'reviewer', 'checks_done', review_positive=review)
    assert act(client, uid, 'admit', 'system').status_code == 422
    ok(client, uid, 'reject', 'system', 'rejected')


def test_errors_and_rollback(client):
    uid = new(client)['id']
    for action, role, code in [('submit', 'reviewer', 403), ('admit', 'system', 409)]:
        response = act(client, uid, action, role)
        assert response.status_code == code and set(response.json()) == {'error', 'detail'}
    assert client.get(f'{PREFIX}/{uid}').json()['status'] == 'draft'
    assert len(client.get(f'{PREFIX}/{uid}/history').json()) == 1
    assert client.get(f'{PREFIX}/{uuid4()}').status_code == 404
    assert client.post(PREFIX, headers=headers('student'), json={}).status_code == 422
    ok(client, uid, 'submit', 'student', 'supervisor_review')
    ok(client, uid, 'record_supervisor', 'supervisor', 'supervisor_checked', supervisor_approved=False)
    assert act(client, uid, 'start_checks', 'system').status_code == 422
    assert client.get(f'{PREFIX}/{uid}/actions', headers=headers('system')).json()['actions'] == ['return_for_revision', 'start_checks']
    assert len(client.get(f'{PREFIX}/{uid}/history').json()) == 3


def test_duplicate_branch_and_validation(client):
    uid = checks(client)
    assert act(client, uid, 'record_norm', 'norm_controller').status_code == 422
    ok(client, uid, 'record_norm', 'norm_controller', 'checks', norm_passed=False)
    assert act(client, uid, 'record_norm', 'norm_controller', norm_passed=True).status_code == 422
    assert client.get(f'{PREFIX}/{uid}').json()['norm_passed'] is False


def test_list_filters(client):
    thesis = new(client)
    response = client.get(PREFIX, params=[('status', 'draft'), ('status', 'admitted'), ('group_name', thesis['group_name']), ('limit', 1), ('offset', 0)])
    assert response.status_code == 200
    assert response.json()['total'] == 1
    assert response.json()['items'][0]['id'] == thesis['id']
    assert client.get(PREFIX, params={'limit': 101}).status_code == 422
    assert client.get(PREFIX, params={'created_from': '2026-01-02T00:00:00Z', 'created_to': '2026-01-01T00:00:00Z'}).status_code == 422


def test_health(client):
    assert client.get('/health').json() == {'status': 'ok', 'db': 'ok'}


def test_history_append_only_postgres(client):
    if engine.dialect.name != 'postgresql':
        pytest.skip('Триггер проверяется только на PostgreSQL')
    uid = new(client)['id']
    with pytest.raises(DBAPIError), engine.begin() as conn:
        conn.execute(text('DELETE FROM thesis_history WHERE thesis_id = :uid'), {'uid': uid})
    assert len(client.get(f'{PREFIX}/{uid}/history').json()) == 1
