from functools import lru_cache

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_ORGANIZER_CODE = 'ORBIT-ADMIN'
DEFAULT_SECURITY_SECRET = 'development-token-secret-change-me'
DEFAULT_CODE_HMAC_SECRET = 'development-code-secret-change-me'


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file='.env',
        env_file_encoding='utf-8',
        case_sensitive=False,
        extra='ignore',
        hide_input_in_errors=True,
    )

    app_name: str = 'Sirius Gate API'
    environment: str = 'production'
    database_url: str = 'sqlite:///./sirius_gate.db'
    organizer_code: str = DEFAULT_ORGANIZER_CODE
    security_secret: str = DEFAULT_SECURITY_SECRET
    code_hmac_secret: str = DEFAULT_CODE_HMAC_SECRET
    access_redeem_limit: int = Field(default=60, ge=1, le=10000)
    access_redeem_window_seconds: int = Field(default=60, ge=1, le=3600)
    access_token_ttl_minutes: int = Field(default=720, ge=5, le=10_080)
    ai_enabled: bool = False
    # 'yandex' — модель Yandex AI Studio; 'local' — встроенный подсказчик без ключей и сети.
    ai_provider: str = 'yandex'
    yandex_ai_api_key: str | None = None
    yandex_ai_folder_id: str | None = None
    yandex_ai_model_uri: str | None = None
    yandex_ai_base_url: str = 'https://ai.api.cloud.yandex.net/v1'
    yandex_ai_timeout_seconds: int = Field(default=20, ge=1, le=120)
    yandex_ai_max_parallel_requests: int = Field(default=8, ge=1, le=64)
    plugins_dir: str | None = None
    plugin_timeout_seconds: float = Field(default=2.0, ge=0.1, le=30.0)
    cors_origins: str = (
        'http://localhost:5173,http://127.0.0.1:5173,'
        'http://localhost:4173,http://127.0.0.1:4173,'
        'http://localhost:4174,http://127.0.0.1:4174'
    )

    @field_validator('environment')
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        normalized = value.strip().casefold()
        if normalized not in {'development', 'production'}:
            raise ValueError('environment must be development or production')
        return normalized

    @model_validator(mode='after')
    def require_production_secrets(self) -> 'Settings':
        if self.environment != 'production':
            return self

        # Учебные значения известны каждому, кто скачал исходники.
        secrets = (
            ('organizer_code', self.organizer_code, DEFAULT_ORGANIZER_CODE),
            ('security_secret', self.security_secret, DEFAULT_SECURITY_SECRET),
            ('code_hmac_secret', self.code_hmac_secret, DEFAULT_CODE_HMAC_SECRET),
        )
        for name, value, default in secrets:
            normalized = value.strip().casefold()
            if not normalized or normalized == default.casefold() or normalized.startswith('replace-'):
                raise ValueError(f'{name} must be changed before starting in production')
            minimum = 16 if name == 'organizer_code' else 32
            if len(normalized) < minimum or len(set(normalized)) < 8 or any(c.isspace() for c in value):
                raise ValueError(f'{name} requires at least {minimum} characters and 8 distinct symbols')
            if name == 'organizer_code' and len(value.upper()) > 80:
                raise ValueError('organizer_code exceeds the login length limit')
        if len({value.strip().casefold() for _, value, _ in secrets}) != len(secrets):
            raise ValueError('Production credentials and secrets must be distinct')
        return self

    @property
    def parsed_cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(',') if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
