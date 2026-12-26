import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.config import Settings
from app.main import create_app


def test_production_disables_schema_creation_and_api_documentation(tmp_path, monkeypatch) -> None:
    database_path = tmp_path / 'production.db'
    settings = Settings(
        environment='production',
        database_url=f'sqlite:///{database_path}',
        organizer_code='test-admin-4G9m2yZ7',
        security_secret='test-security-secret-ABCDEF0123456789',
        code_hmac_secret='test-code-secret-0123456789ABCDEF',
    )
    app = create_app(settings)

    def fail_if_called() -> None:
        raise AssertionError('production startup must not call create_all')

    monkeypatch.setattr(app.state.database, 'create_schema', fail_if_called)

    with TestClient(app) as client:
        assert client.get('/api/v1/health').status_code == 200
        assert client.get('/docs').status_code == 404
        assert client.get('/redoc').status_code == 404
        assert client.get('/openapi.json').status_code == 404


@pytest.mark.parametrize('field', ['organizer_code', 'security_secret', 'code_hmac_secret'])
@pytest.mark.parametrize('value', ['', '   ', 'abc', 'a' * 40, 'replace-with-generated-value', None])
def test_production_rejects_unconfigured_secrets(field: str, value: str | None) -> None:
    settings = {
        'environment': ' Production ',
        'organizer_code': 'test-admin-4G9m2yZ7',
        'security_secret': 'test-security-secret-ABCDEF0123456789',
        'code_hmac_secret': 'test-code-secret-0123456789ABCDEF',
    }
    settings[field] = Settings.model_fields[field].default if value is None else value

    with pytest.raises(ValidationError, match=field) as error:
        Settings(_env_file=None, **settings)

    assert 'test-security-secret-ABCDEF0123456789' not in str(error.value)
    assert 'test-code-secret-0123456789ABCDEF' not in str(error.value)


def test_production_environment_is_normalized() -> None:
    settings = Settings(
        _env_file=None,
        environment=' Production ',
        organizer_code='test-admin-4G9m2yZ7',
        security_secret='test-security-secret-ABCDEF0123456789',
        code_hmac_secret='test-code-secret-0123456789ABCDEF',
    )

    assert settings.environment == 'production'


def test_development_can_use_demo_credentials() -> None:
    settings = Settings(_env_file=None, environment='development')

    assert settings.organizer_code == 'ORBIT-ADMIN'
