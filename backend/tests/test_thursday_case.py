"""HTTP and transaction acceptance tests against an isolated PostgreSQL schema."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from os import environ
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient
from psycopg import sql
from psycopg.conninfo import make_conninfo
import pytest

CASE = '/api/cases/THU-001'
COORD = ('coordinator', 'test-only-coordinator')
STORES = ('stores', 'test-only-stores')


@pytest.fixture
def workspace(monkeypatch):
    base = environ['DATABASE_URL']
    schema = 'test_' + uuid4().hex
    with psycopg.connect(base, autocommit=True) as admin:
        admin.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
        dsn = make_conninfo(base, options=f'-c search_path={schema}')
        monkeypatch.setenv('DATABASE_URL', dsn)
        monkeypatch.setenv('CARELOOP_COORDINATOR_PASSWORD', COORD[1])
        monkeypatch.setenv('CARELOOP_STORES_PASSWORD', STORES[1])
        try:
            from careloop.api.main import app
            with TestClient(app) as client:
                yield client, dsn
        finally:
            admin.execute(sql.SQL('DROP SCHEMA {} CASCADE').format(sql.Identifier(schema)))


def options(snapshot):
    return {option['id']: option for option in snapshot['options']}


def test_dated_supply_and_session_constraints(workspace):
    client, _ = workspace
    fixture = client.get(CASE).json()
    initial = options(fixture)
    assert fixture['on_hand'] - fixture['protected'] == 6
    assert initial['none']['missing_quantity'] == 4
    assert initial['buy4']['total_cost'] == 680
    assert initial['transfer']['total_cost'] == 240
    assert initial['transfer']['session_status'] == 'Ready'

    def update(**changes):
        result = client.patch(CASE, auth=COORD, json=changes)
        assert result.status_code == 200, result.text
        return options(result.json())['transfer']

    friday = update(transfer_at='2026-12-04T08:00:00+01:00')
    assert (friday['supply_status'], friday['missing_quantity']) == ('Blocked', 4)
    assert client.post(CASE + '/reserve', auth=STORES).status_code == 409
    # Thursday in WAT; the UTC representation must produce the same decision.
    unconfirmed = update(transfer_at='2026-12-03T07:00:00Z', staff=None)
    assert (unconfirmed['supply_status'], unconfirmed['session_status']) == ('Ready', 'Needs information')
    assert update(staff=True, room=False)['session_status'] == 'Blocked'
    assert client.patch(CASE, auth=COORD, json={'transfer_at':'2026-12-03T08:00:00'}).status_code == 422


def test_roles_reservation_and_receipt(workspace):
    client, _ = workspace
    reserve, receive = CASE + '/reserve', CASE + '/receive'
    assert client.post(reserve).status_code == 401
    assert client.post(reserve, auth=COORD).status_code == 403
    assert client.post(receive, auth=COORD).status_code == 409
    assert client.get('/api/me', auth=('stores','incorrect')).status_code == 401
    held = client.post(reserve, auth=STORES).json()
    assert (held['reservation'], held['on_hand']) == ('reserved', 8)
    assert client.post(reserve, auth=STORES).status_code == 409
    assert client.patch(CASE, auth=COORD, json={'transfer_at':'2026-12-04T08:00:00+01:00'}).status_code == 409
    assert client.post(receive, auth=STORES).status_code == 403
    for _ in range(2):
        delivered = client.post(receive, auth=COORD).json()
        assert (delivered['reservation'], delivered['on_hand'], delivered['protected']) == ('received',12,2)
        assert delivered['batch_id'] == 'B-DEC10'
    assert client.get(CASE).json()['reservation'] == 'received'


def test_competing_cases_cannot_claim_same_four_packs(workspace):
    client, dsn = workspace
    second = '/api/cases/THU-002'
    with psycopg.connect(dsn) as conn:
        conn.execute("""INSERT INTO careloop_cases
            SELECT (jsonb_populate_record(NULL::careloop_cases,
            to_jsonb(c) || '{"case_id":"THU-002"}'::jsonb)).*
            FROM careloop_cases c WHERE case_id='THU-001'""")
    def claim(path):
        return client.post(path + '/reserve', auth=STORES).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        codes = list(pool.map(claim, [CASE, second]))
    assert sorted(codes) == [200, 409]
    assert client.get(second).status_code in (401, 403, 404)
    loser = [CASE, second][codes.index(409)]
    losing_case = client.get(loser, auth=STORES).json()
    assert losing_case['reservation'] == 'offered'
    assert options(losing_case)['transfer']['missing_quantity'] == 4


def test_demo_is_opt_in(workspace, monkeypatch):
    client, _ = workspace
    monkeypatch.delenv('CARELOOP_DEMO_ENABLED', raising=False)
    assert client.get('/api/demo').json() == {'enabled': False}
    assert client.post('/api/demo').status_code == 404
    assert client.get('/api/me', auth=COORD).status_code == 200


def test_demo_roles_share_only_their_own_workspace(workspace, monkeypatch):
    client, dsn = workspace
    monkeypatch.setenv('CARELOOP_DEMO_ENABLED', '1')
    assert client.get('/api/demo').json() == {'enabled': True}
    assert client.patch(CASE, auth=COORD, json={'staff': None}).status_code == 200

    first_result = client.post('/api/demo')
    assert first_result.status_code == 201
    assert first_result.headers['Cache-Control'] == 'no-store'
    first = first_result.json()
    second = client.post('/api/demo').json()
    assert first['case']['case_id'] == 'THU-001'
    assert first['case']['batch_id'] == 'B-DEC10'
    assert first['case']['staff'] is True  # Regular changes are not seed inputs.
    coordinator = {'Authorization': 'Bearer ' + first['tokens']['coordinator']}
    stores = {'Authorization': 'Bearer ' + first['tokens']['stores']}
    visitor = {'Authorization': 'Bearer ' + second['tokens']['coordinator']}
    assert client.get('/api/me', headers=coordinator).json() == {'role': 'coordinator', 'hospital': 'A'}
    assert client.post(CASE + '/reserve', headers=coordinator).status_code == 403
    reserved = client.post(CASE + '/reserve', headers=stores)
    assert reserved.status_code == 200
    assert reserved.json()['reservation'] == 'reserved'
    assert reserved.json()['on_hand'] == 8
    assert client.get(CASE, headers=coordinator).json()['reservation'] == 'reserved'
    assert client.post(CASE + '/receive', headers=stores).status_code == 403
    assert client.post(CASE + '/receive', headers=coordinator).json()['on_hand'] == 12
    assert client.get(CASE, headers=visitor).json()['reservation'] == 'offered'
    assert client.get(CASE, auth=COORD).json()['reservation'] == 'offered'
    assert client.get(CASE, auth=COORD).json()['staff'] is None

    digest = sha256(first['tokens']['coordinator'].encode()).hexdigest()
    with psycopg.connect(dsn) as conn:
        internal_id, = conn.execute('SELECT case_id FROM careloop_demo_sessions WHERE coordinator_token_hash = %s',
                                    (digest,)).fetchone()
        conn.execute("""INSERT INTO careloop_cases
            SELECT (jsonb_populate_record(NULL::careloop_cases,
            to_jsonb(c) || '{"case_id":"THU-002"}'::jsonb)).*
            FROM careloop_cases c WHERE case_id='THU-001'""")
    assert client.get('/api/cases/THU-002', headers=coordinator).status_code == 404
    assert client.patch('/api/cases/THU-002', headers=coordinator, json={'staff': False}).status_code == 404
    assert client.get('/api/cases/' + internal_id, auth=COORD).status_code == 404
    assert client.get('/api/cases/' + internal_id, headers=visitor).status_code == 404

    with psycopg.connect(dsn) as conn:
        conn.execute("UPDATE careloop_demo_sessions SET expires_at = statement_timestamp() WHERE case_id = %s",
                     (internal_id,))
    assert client.get(CASE, headers=coordinator).status_code == 401
    assert client.post(CASE + '/reserve', headers=stores).status_code == 401
    assert client.post('/api/demo').status_code == 201
    with psycopg.connect(dsn) as conn:
        assert conn.execute('SELECT 1 FROM careloop_cases WHERE case_id = %s', (internal_id,)).fetchone() is None
        assert conn.execute('SELECT 1 FROM careloop_batches WHERE batch_id = %s',
                            (internal_id + '/B-DEC10',)).fetchone() is None
    assert client.get(CASE, headers=visitor).json()['reservation'] == 'offered'
    monkeypatch.delenv('CARELOOP_DEMO_ENABLED')
    assert client.get(CASE, headers=visitor).status_code == 401 
