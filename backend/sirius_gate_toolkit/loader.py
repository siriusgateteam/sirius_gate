"""Безопасная загрузка однофайловых Python-плагинов SiriusGate Toolkit."""

from __future__ import annotations

import builtins
import importlib.util
import time
from dataclasses import dataclass
from pathlib import Path

from .contract import TOOLKIT_VERSION, PluginMeta, TaskPlugin
from .sandbox_exec import DEFAULT_PLUGIN_TIMEOUT_SECONDS, run_with_timeout
from .validator import (
    ALLOWED_CUSTOM_PACKAGES,
    FORBIDDEN_BUILTINS,
    FORBIDDEN_STDLIB_MODULES,
    PluginValidationReport,
    ValidationIssue,
    check_plugin_source_static,
    validate_plugin_behavior,
)


class PluginLoadError(RuntimeError):
    """Ошибка проверки или загрузки плагина."""

    def __init__(self, message: str, report: PluginValidationReport) -> None:
        super().__init__(message)
        self.report = report


@dataclass(frozen=True)
class LoadedPlugin:
    plugin: TaskPlugin
    meta: PluginMeta
    source_path: Path | None
    report: PluginValidationReport


def _restricted_builtins() -> dict[str, object]:
    """Сформировать ограниченный набор builtins на время импорта плагина."""
    original_import = builtins.__import__

    def _safe_import(name: str, globals_dict=None, locals_dict=None, fromlist=(), level: int = 0):
        if level != 0:
            raise ImportError('Относительные импорты запрещены в плагинах SiriusGate Toolkit.')
        root = name.split('.')[0]
        if root in FORBIDDEN_STDLIB_MODULES or root == 'app' or root.startswith('plugins'):
            raise ImportError(f'Импорт модуля {root!r} запрещён политикой безопасности плагинов.')
        if root not in ALLOWED_CUSTOM_PACKAGES and root not in _STDLIB_SAFE:
            raise ImportError(f'Сторонний модуль {root!r} не разрешён в плагинах SiriusGate Toolkit.')
        return original_import(name, globals_dict, locals_dict, fromlist, level)

    safe = {key: value for key, value in builtins.__dict__.items() if key not in FORBIDDEN_BUILTINS}
    safe['__import__'] = _safe_import
    return safe


import sys  # noqa: E402

_STDLIB_SAFE = frozenset(getattr(sys, 'stdlib_module_names', frozenset())) - FORBIDDEN_STDLIB_MODULES


def load_plugin_source(
    source: str,
    *,
    source_name: str = '<memory>',
    source_path: Path | None = None,
    timeout_seconds: float = DEFAULT_PLUGIN_TIMEOUT_SECONDS,
    seeds_per_level: int = 2,
    raise_on_error: bool = True,
) -> tuple[LoadedPlugin | None, PluginValidationReport]:
    """Проверить исходный код плагина, безопасно загрузить его и прогнать динамические тесты."""
    started = time.perf_counter()
    static_issues = check_plugin_source_static(source, source_name=source_name)
    static_passed = not any(item.severity == 'error' for item in static_issues)
    if not static_passed:
        report = PluginValidationReport(
            source_name=source_name,
            passed=False,
            issues=static_issues,
            checks={
                'static_security_ast': {
                    'passed': False,
                    'detail': f'Нарушений при статическом анализе: {len(static_issues)}',
                }
            },
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        if raise_on_error:
            raise PluginLoadError(static_issues[0].message, report)
        return None, report

    module_namespace: dict[str, object] = {
        '__name__': f'sirius_gate_plugin_{abs(hash(source_name))}',
        '__file__': str(source_path) if source_path else source_name,
        '__builtins__': _restricted_builtins(),
    }

    try:
        compiled = compile(source, source_name, 'exec')
        run_with_timeout(
            lambda: exec(compiled, module_namespace),  # noqa: S102
            timeout_seconds=timeout_seconds,
            label=f'import:{source_name}',
        )
    except Exception as error:  # noqa: BLE001
        issue = ValidationIssue(
            severity='error',
            code='IMPORT_FAILED',
            message=f'Не удалось загрузить плагин `{source_name}`: {error}',
        )
        report = PluginValidationReport(
            source_name=source_name,
            passed=False,
            issues=[*static_issues, issue],
            checks={
                'static_security_ast': {'passed': True, 'detail': 'Статический анализ пройден'},
                'module_load': {'passed': False, 'detail': str(error)},
            },
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        if raise_on_error:
            raise PluginLoadError(issue.message, report) from error
        return None, report

    plugin = module_namespace.get('PLUGIN')
    if not isinstance(plugin, TaskPlugin):
        issue = ValidationIssue(
            severity='error',
            code='MISSING_PLUGIN_EXPORT',
            message='Файл плагина обязан определять объект `PLUGIN` (экземпляр `TaskPlugin`).',
        )
        report = PluginValidationReport(
            source_name=source_name,
            passed=False,
            issues=[*static_issues, issue],
            checks={
                'static_security_ast': {'passed': True, 'detail': 'Статический анализ пройден'},
                'module_load': {'passed': False, 'detail': 'Объект PLUGIN не найден'},
            },
            duration_ms=int((time.perf_counter() - started) * 1000),
        )
        if raise_on_error:
            raise PluginLoadError(issue.message, report)
        return None, report

    behavior_report = validate_plugin_behavior(
        plugin, source_name=source_name, timeout_seconds=timeout_seconds, seeds_per_level=seeds_per_level
    )
    merged_checks = {
        'static_security_ast': {'passed': True, 'detail': 'Запрещённых импортов, I/O и браузерного кода нет'},
        'module_load': {'passed': True, 'detail': f'Модуль загружен, версия toolkit {TOOLKIT_VERSION}'},
        **behavior_report.checks,
    }
    merged_issues = [*static_issues, *behavior_report.issues]
    final_report = PluginValidationReport(
        source_name=source_name,
        passed=behavior_report.passed and static_passed,
        plugin_name=behavior_report.plugin_name,
        plugin_version=behavior_report.plugin_version,
        plugin_author=behavior_report.plugin_author,
        toolkit_version=behavior_report.toolkit_version,
        platform_toolkit_version=TOOLKIT_VERSION,
        issues=merged_issues,
        checks=merged_checks,
        duration_ms=int((time.perf_counter() - started) * 1000),
    )
    if not final_report.passed:
        first_msg = final_report.errors[0].message if final_report.errors else 'Проверка плагина не пройдена.'
        if raise_on_error:
            raise PluginLoadError(first_msg, final_report)
        return None, final_report

    return (
        LoadedPlugin(plugin=plugin, meta=plugin.meta, source_path=source_path, report=final_report),
        final_report,
    )


def load_plugin_file(
    path: str | Path,
    *,
    timeout_seconds: float = DEFAULT_PLUGIN_TIMEOUT_SECONDS,
    seeds_per_level: int = 2,
    raise_on_error: bool = True,
) -> tuple[LoadedPlugin | None, PluginValidationReport]:
    """Прочитать файл плагина с диска, проверить его и вернуть LoadedPlugin."""
    file_path = Path(path).resolve()
    if not file_path.is_file() or file_path.suffix != '.py':
        issue = ValidationIssue(
            severity='error',
            code='FILE_NOT_FOUND',
            message=f'Файл плагина не найден или не является .py-файлом: {file_path}',
        )
        report = PluginValidationReport(source_name=str(file_path), passed=False, issues=[issue])
        if raise_on_error:
            raise PluginLoadError(issue.message, report)
        return None, report
    source = file_path.read_text(encoding='utf-8')
    return load_plugin_source(
        source,
        source_name=file_path.name,
        source_path=file_path,
        timeout_seconds=timeout_seconds,
        seeds_per_level=seeds_per_level,
        raise_on_error=raise_on_error,
    )


# Оставляем импорт importlib.util доступным для инструментов инспекции при необходимости.
_ = importlib.util
