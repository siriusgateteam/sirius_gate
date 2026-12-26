import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response

from .access_rate_limit import AccessRateLimiter
from .ai import provider_from_settings
from .api import router
from .config import Settings, get_settings
from .database import Database
from .toolkit_bridge import PluginManager


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    is_production = resolved_settings.environment.casefold() == 'production'
    database = Database(resolved_settings.database_url)
    ai_provider = provider_from_settings(resolved_settings)
    plugin_manager = PluginManager(
        resolved_settings.plugins_dir,
        timeout_seconds=resolved_settings.plugin_timeout_seconds,
        isolated=is_production,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        if not is_production:
            database.create_schema()
        if resolved_settings.plugins_dir:
            plugin_manager.sync_directory()
        yield
        plugin_manager.unload_all()
        if ai_provider is not None:
            ai_provider.close()
        database.dispose()

    application = FastAPI(
        title=resolved_settings.app_name,
        version='0.1.0',
        lifespan=lifespan,
        docs_url=None if is_production else '/docs',
        redoc_url=None if is_production else '/redoc',
        openapi_url=None if is_production else '/openapi.json',
    )

    @application.middleware('http')
    async def protect_api_responses(request: Request, call_next):
        response = await call_next(request)
        response.headers['Cache-Control'] = 'private, no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        return response

    @application.exception_handler(RequestValidationError)
    async def invalid_request(_request: Request, error: RequestValidationError) -> Response:
        # Не возвращаем введённые коды и другие исходные данные в сообщении об ошибке.
        details = [{'type': item['type'], 'loc': item['loc'], 'msg': item['msg']} for item in error.errors()]
        return Response(
            content=json.dumps({'detail': details}, ensure_ascii=True),
            status_code=422,
            media_type='application/json',
        )

    application.state.access_rate_limiter = AccessRateLimiter(
        resolved_settings.access_redeem_limit, resolved_settings.access_redeem_window_seconds
    )
    application.state.settings = resolved_settings
    application.state.database = database
    application.state.ai_provider = ai_provider
    application.state.plugin_manager = plugin_manager
    application.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.parsed_cors_origins,
        allow_credentials=False,
        allow_methods=['*'],
        allow_headers=['Authorization', 'Content-Type'],
        expose_headers=['Content-Disposition'],
    )
    application.include_router(router)
    return application


app = create_app()
