import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app
from app.tasks.python_programming import evaluate, generate
from app.telemetry import _redact_text
from sirius_gate_toolkit.process_runner import ProcessPlugin, load_process_plugin
from sirius_gate_toolkit.sandbox_exec import PluginTimeoutError


def test_access_quota_uses_socket_peer(tmp_path):
    settings = Settings(
        environment='development',
        database_url=f'sqlite:///{tmp_path / "access.db"}',
        access_redeem_limit=2,
        plugins_dir=None,
    )
    with TestClient(create_app(settings)) as client:
        for index in range(2):
            assert (
                client.post(
                    '/api/v1/access/redeem',
                    json={'code': 'test-invalid-code'},
                    headers={'X-Forwarded-For': f'192.0.2.{index + 1}'},
                ).status_code
                == 401
            )
        result = client.post('/api/v1/access/redeem', json={'code': 'test-invalid-code'})
        assert result.status_code == 429
        assert int(result.headers['Retry-After']) > 0


def test_default_startup_rejects_demo_secrets(monkeypatch):
    for name in ('ENVIRONMENT', 'ORGANIZER_CODE', 'SECURITY_SECRET', 'CODE_HMAC_SECRET'):
        monkeypatch.delenv(name, raising=False)
    with pytest.raises(ValidationError, match='organizer_code'):
        Settings(_env_file=None)


def test_failed_hidden_python_case_does_not_expose_input():
    public, private = generate(1234, 2, {})
    result = evaluate(f'def solve(numbers):\n    return {public["sample_output"]}', private)
    assert result['correct'] is False
    assert result['feedback'].startswith('Публичный пример пройден.')
    assert '[' not in result['feedback']


def test_telemetry_masks_recognizable_credentials():
    text = 'План решения сохранён. API_KEY: test-marker; Контакт test@example.invalid'
    assert _redact_text(text) == 'План решения сохранён. [REDACTED]; Контакт [REDACTED]'


def test_plugin_worker_timeout_and_recovery():
    source = """
from time import sleep
from sirius_gate_toolkit import TaskPlugin

class Demo(TaskPlugin):
    def generate_variant(self, *args): pass
    def validate_variant(self, *args): pass
    def check_answer(self, *args): pass
    def get_display(self, *args): pass
    def get_model_context(self, public):
        if public['slow']:
            sleep(10)
        return {'ok': True}

PLUGIN = Demo()
"""
    plugin = ProcessPlugin(source, 'test.py', 2, False)
    with pytest.raises(PluginTimeoutError):
        plugin.get_model_context({'slow': True})
    assert plugin.get_model_context({'slow': False}) == {'ok': True}


def test_production_worker_fails_closed_without_sandbox(monkeypatch):
    monkeypatch.setattr('sirius_gate_toolkit.process_runner.shutil.which', lambda _: None)
    loaded, report = load_process_plugin('pass', 'test.py', 1, True)
    assert loaded is None
    assert report.errors[0].code == 'PLUGIN_WORKER_FAILED'


def test_shared_login_quota_and_revocation_survive_restart(tmp_path):
    settings = Settings(
        _env_file=None,
        environment='development',
        database_url=f'sqlite:///{tmp_path / "shared.db"}',
        access_redeem_limit=1,
    )
    path = '/api/v1/access/redeem'
    with TestClient(create_app(settings)) as first, TestClient(create_app(settings)) as second:

        def login():
            response = first.post(path, json={'code': settings.organizer_code})
            assert response.headers['cache-control'] == 'private, no-store'
            return {'Authorization': 'Bearer ' + response.json()['access_token']}

        old, other = login(), login()
        assert first.post('/api/v1/access/logout', headers=old).status_code == 204
        assert second.get('/api/v1/contests', headers=old).status_code == 401
        assert second.get('/api/v1/contests', headers=other).status_code == 200
        assert first.post(path, json={'code': 'bad'}).status_code == 401
        assert second.post(path, json={'code': 'bad'}).status_code == 429
    with TestClient(create_app(settings)) as restarted:
        assert restarted.get('/api/v1/contests', headers=old).status_code == 401
        assert restarted.post(path, json={'code': 'bad'}).status_code == 429


def test_external_plugins_require_isolation_in_development_and_cli(monkeypatch, tmp_path):
    from app.toolkit_bridge import PluginManager
    from sirius_gate_toolkit.cli import main

    monkeypatch.setattr('sirius_gate_toolkit.process_runner.shutil.which', lambda _: None)
    source = 'pass'
    path = tmp_path / 'mirror_lab.py'
    path.write_text(source)
    manager = PluginManager(tmp_path, isolated=False)
    for origin in (None, path):
        loaded, report = manager.validate_source(source, path.name, origin)
        assert loaded is None
        assert report.errors[0].code == 'PLUGIN_WORKER_FAILED'
    assert main(['check', str(path)]) == 1
