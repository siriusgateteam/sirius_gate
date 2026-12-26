from fastapi import APIRouter, HTTPException, Request
from sqlalchemy import select

from ..dependencies import SessionDependency, SettingsDependency
from ..schemas import HealthResponse

router = APIRouter()


@router.get('/health', response_model=HealthResponse)
def health(settings: SettingsDependency) -> HealthResponse:
    return HealthResponse(status='ok', service=settings.app_name)


@router.get('/ready', response_model=HealthResponse)
def ready(request: Request, session: SessionDependency, settings: SettingsDependency) -> HealthResponse:
    """Ready only when the database answers a query."""

    manager = request.app.state.plugin_manager
    if manager.plugins_dir and (not manager.loaded or manager.rejected):
        raise HTTPException(status_code=503, detail='Plugin configuration unavailable')
    session.execute(select(1))
    return HealthResponse(status='ok', service=settings.app_name)
