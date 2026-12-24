"""API управления и автоматической проверки плагинов SiriusGate Toolkit (только организатор)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from pydantic import BaseModel, Field

from sirius_gate_toolkit import load_plugin_source

from ..dependencies import OrganizerDependency

router = APIRouter(prefix='/plugins')


class PluginValidateRequest(BaseModel):
    filename: str = Field(default='plugin.py', min_length=1, max_length=120)
    source: str = Field(min_length=1, max_length=250_000)


@router.get('')
def list_plugins(request: Request, _organizer: OrganizerDependency) -> dict[str, Any]:
    """Показать версию SiriusGate Toolkit, подключённые и отклонённые плагины."""
    manager = request.app.state.plugin_manager
    return manager.status()


@router.post('/sync')
def sync_plugins(request: Request, _organizer: OrganizerDependency) -> dict[str, Any]:
    """Пересканировать каталог плагинов и перепроверить подключаемые модули."""
    manager = request.app.state.plugin_manager
    return manager.sync_directory()


@router.post('/validate')
def validate_plugin_code(
    payload: PluginValidateRequest, request: Request, _organizer: OrganizerDependency
) -> dict[str, Any]:
    """Проверить исходный код однофайлового плагина и вернуть структурированный и Markdown-отчёт."""
    timeout = request.app.state.settings.plugin_timeout_seconds
    _loaded, report = load_plugin_source(
        payload.source,
        source_name=payload.filename,
        timeout_seconds=timeout,
        seeds_per_level=2,
        raise_on_error=False,
    )
    return {'report': report.to_dict(), 'markdown': report.to_markdown()}
