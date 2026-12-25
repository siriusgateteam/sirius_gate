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
