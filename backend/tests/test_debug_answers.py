"""Answer access is restricted to the organizer sandbox."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.models import Contest


def auth(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


def _settings(database_path) -> Settings:
    return Settings(
        database_url=f'sqlite:///{database_path}',
        organizer_code='ORBIT-ADMIN',
        security_secret='test-token-secret-that-is-long',
        code_hmac_secret='test-code-secret-that-is-different',
    )


def _prepare_participant(client, *, task_config: dict) -> tuple[str, str]:
    organizer = client.post('/api/v1/access/redeem', json={'code': 'ORBIT-ADMIN'}).json()['access_token']
    contest = client.post(
        '/api/v1/contests',
        headers=auth(organizer),
        json={'title': 'Debug answers', 'task_config': task_config},
    ).json()
    client.post(
        f'/api/v1/contests/{contest["id"]}/enrollments',
        headers=auth(organizer),
        json={'participants': [{'external_ref': 'debug-001', 'display_name': 'Отладчик'}]},
    )
    code = client.post(f'/api/v1/contests/{contest["id"]}/codes', headers=auth(organizer), json={}).json()[
        'items'
    ][0]['code']
    client.post(f'/api/v1/contests/{contest["id"]}/publish', headers=auth(organizer))
    participant = client.post('/api/v1/access/redeem', json={'code': code}).json()['access_token']
    return participant, contest['id']


def test_cannot_publish_contest_with_debug_answers(tmp_path):
    with TestClient(create_app(_settings(tmp_path / 'debug-on.db'))) as client:
        organizer = client.post('/api/v1/access/redeem', json={'code': 'ORBIT-ADMIN'}).json()['access_token']
        created = client.post(
            '/api/v1/contests',
            headers=auth(organizer),
            json={'title': 'Debug answers', 'task_config': {'debug_reveal_answers': True}},
        )
        assert created.status_code == 201
        rejected = client.post(f'/api/v1/contests/{created.json()["id"]}/publish', headers=auth(organizer))
        assert rejected.status_code == 409
        assert rejected.json()['detail']['code'] == 'DEBUG_ANSWERS_ENABLED'

        sandbox = client.post(
            '/api/v1/sandbox/tasks',
            headers=auth(organizer),
            json={'family': 'token_zendo', 'difficulty': 2, 'seed': 12345},
        )
        assert sandbox.status_code == 200
        assert sandbox.json()['reference_answer'].startswith('/answer ')


def test_debug_answer_is_forbidden_without_the_toggle(tmp_path):
    application = create_app(_settings(tmp_path / 'debug-off.db'))
    with TestClient(application) as client:
        participant, contest_id = _prepare_participant(
            client,
            task_config={
                'families': [
                    {'family': 'token_zendo', 'weight': 1, 'initial_difficulty': 1, 'max_difficulty': 5}
                ]
            },
        )
        client.post('/api/v1/participant/attempts/start', headers=auth(participant))
        task = client.get('/api/v1/participant/tasks/current', headers=auth(participant)).json()['task']

        # A contest published by a previous version may still carry the old flag.
        with application.state.database.session_factory() as session:
            contest = session.get(Contest, contest_id)
            contest.task_config = {**contest.task_config, 'debug_reveal_answers': True}
            session.commit()

        forbidden = client.get(
            f'/api/v1/participant/tasks/{task["id"]}/debug-answer', headers=auth(participant)
        )
        assert forbidden.status_code == 403
        assert forbidden.json()['detail']['code'] == 'DEBUG_ANSWERS_DISABLED'
