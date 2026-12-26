"""Мост между однофайловыми плагинами SiriusGate Toolkit и ядром Sirius Gate.

Адаптирует контракт ``TaskPlugin`` к внутреннему ``TaskFamily``, обеспечивая:
- автоматическую проверку плагина до подключения;
- контроль версии SiriusGate Toolkit;
- детерминированный RNG и ограничение времени работы функций плагина;
- декларативное описание сцены (``kind = 'toolkit_canvas'``) без браузерного кода;
- изоляцию скрытых параметров в контексте БЯМ.
"""

from __future__ import annotations

import copy
import logging
from pathlib import Path
from threading import RLock
from typing import Any

from app.task_support.family import FamilyCard, State, TaskFamily, Transition, Variant
from app.tasks.registry import BUILTIN_FAMILIES, register_family, unregister_family
from sirius_gate_toolkit import (
    DEFAULT_PLUGIN_TIMEOUT_SECONDS,
    TOOLKIT_VERSION,
    LoadedPlugin,
    PluginValidationReport,
    make_rng,
    run_with_timeout,
)
from sirius_gate_toolkit.bundled import is_bundled
from sirius_gate_toolkit.process_runner import MAX_SOURCE, ProcessPlugin, load_process_plugin, rejected

logger = logging.getLogger(__name__)

TOOLKIT_CANVAS_KIND = 'toolkit_canvas'
MAX_GENERATION_ATTEMPTS = 8
_PUBLIC_SNAPSHOT_KEY = '_toolkit_public_snapshot'


def _strip_internal_public(public_state: State) -> State:
    """Вернуть копию публичного состояния плагина без служебных полей обёртки."""
    return {
        key: copy.deepcopy(value)
        for key, value in public_state.items()
        if key not in {'kind', 'prompt', 'response_hint', 'scene', 'plugin_meta'}
    }


def _invoke(loaded, fn, *, timeout_seconds, label):
    if isinstance(loaded.plugin, ProcessPlugin):
        return fn()
    return run_with_timeout(fn, timeout_seconds=timeout_seconds, label=label)


def _build_public_envelope(
    loaded: LoadedPlugin, prompt: str, response_hint: str, plugin_public: State, *, timeout_seconds: float
) -> State:
    descriptor = _invoke(
        loaded,
        lambda: loaded.plugin.get_display(copy.deepcopy(plugin_public)),
        timeout_seconds=timeout_seconds,
        label=f'{loaded.meta.name}.get_display',
    )
    scene = descriptor.to_dict()
    return {
        **copy.deepcopy(plugin_public),
        'kind': TOOLKIT_CANVAS_KIND,
        'prompt': prompt,
        'response_hint': response_hint,
        'scene': scene,
        'plugin_meta': {
            'name': loaded.meta.name,
            'title': loaded.meta.title,
            'version': loaded.meta.version,
            'author': loaded.meta.author,
            'toolkit_version': loaded.meta.toolkit_version,
        },
    }


def plugin_to_family(
    loaded: LoadedPlugin, *, timeout_seconds: float = DEFAULT_PLUGIN_TIMEOUT_SECONDS
) -> TaskFamily:
    """Преобразовать проверенный ``LoadedPlugin`` в ``TaskFamily`` для ядра."""
    plugin = loaded.plugin
    meta = loaded.meta

    def _generate(seed: int, difficulty: int, context: State) -> tuple[State, State]:
        last_reason = 'variant_invalid'
        for attempt in range(MAX_GENERATION_ATTEMPTS):
            rng = make_rng(seed, salt='' if attempt == 0 else f'retry:{attempt}')
            variant = _invoke(
                loaded,
                lambda r=rng: plugin.generate_variant(difficulty, r, copy.deepcopy(context)),
                timeout_seconds=timeout_seconds,
                label=f'{meta.name}.generate_variant',
            )
            validation = _invoke(
                loaded,
                lambda v=variant: plugin.validate_variant(v, difficulty),
                timeout_seconds=timeout_seconds,
                label=f'{meta.name}.validate_variant',
            )
            if validation.valid:
                public_envelope = _build_public_envelope(
                    loaded,
                    variant.prompt,
                    variant.response_hint,
                    variant.public_state,
                    timeout_seconds=timeout_seconds,
                )
                private_envelope = {
                    **copy.deepcopy(variant.private_state),
                    _PUBLIC_SNAPSHOT_KEY: copy.deepcopy(variant.public_state),
                }
                return public_envelope, private_envelope
            last_reason = validation.reason
        raise RuntimeError(
            f'Плагин {meta.name!r} не смог построить валидный вариант за {MAX_GENERATION_ATTEMPTS} '
            f'попыток ({last_reason}).'
        )

    def _evaluate(answer: str, private_state: State) -> State:
        clean_private = {
            key: copy.deepcopy(value) for key, value in private_state.items() if key != _PUBLIC_SNAPSHOT_KEY
        }
        public_snapshot = copy.deepcopy(private_state.get(_PUBLIC_SNAPSHOT_KEY) or {})
        checked = _invoke(
            loaded,
            lambda: plugin.check_answer(answer, clean_private, public_snapshot),
            timeout_seconds=timeout_seconds,
            label=f'{meta.name}.check_answer',
        )
        return checked.to_evaluation_dict()

    def _make_action(action_type: str):
        def _handler(payload: State, public_state: State, private_state: State) -> Transition:
            clean_public = _strip_internal_public(public_state)
            clean_private = {
                key: copy.deepcopy(value)
                for key, value in private_state.items()
                if key != _PUBLIC_SNAPSHOT_KEY
            }
            result = _invoke(
                loaded,
                lambda: plugin.apply_action(action_type, copy.deepcopy(payload), clean_public, clean_private),
                timeout_seconds=timeout_seconds,
                label=f'{meta.name}.apply_action.{action_type}',
            )
            next_public_envelope = _build_public_envelope(
                loaded,
                str(public_state.get('prompt', '')),
                str(public_state.get('response_hint', '/answer done')),
                result.public_state,
                timeout_seconds=timeout_seconds,
            )
            next_private_envelope = {
                **copy.deepcopy(result.private_state),
                _PUBLIC_SNAPSHOT_KEY: copy.deepcopy(result.public_state),
            }
            return Transition(
                public_state=next_public_envelope,
                private_state=next_private_envelope,
                accepted=result.accepted,
                reason=result.reason,
                message=result.message,
                normalized_input=result.normalized_input,
                completed=result.completed,
                evaluation_state=result.evaluation.to_evaluation_dict() if result.evaluation else None,
            )

        return _handler

    def _reference_answer(private_state: State) -> tuple[str, list[str]]:
        clean_private = {
            key: copy.deepcopy(value) for key, value in private_state.items() if key != _PUBLIC_SNAPSHOT_KEY
        }
        return _invoke(
            loaded,
            lambda: plugin.reference_answer(clean_private),
            timeout_seconds=timeout_seconds,
            label=f'{meta.name}.reference_answer',
        )

    def _debug_details(private_state: State) -> list[str]:
        clean_private = {
            key: copy.deepcopy(value) for key, value in private_state.items() if key != _PUBLIC_SNAPSHOT_KEY
        }
        return _invoke(
            loaded,
            lambda: plugin.debug_details(clean_private),
            timeout_seconds=timeout_seconds,
            label=f'{meta.name}.debug_details',
        )

    def _ai_context(public_state: State) -> State:
        clean_public = _strip_internal_public(public_state)
        return _invoke(
            loaded,
            lambda: plugin.get_model_context(clean_public),
            timeout_seconds=timeout_seconds,
            label=f'{meta.name}.get_model_context',
        )

    return TaskFamily(
        key=meta.name,
        version=meta.version,
        generate=_generate,
        evaluate=_evaluate,
        actions={
            'apply_op': _make_action('apply_op'),
            'undo': _make_action('undo'),
            'reset': _make_action('reset'),
            'probe': _make_action('probe'),
            'hint': _make_action('hint'),
        },
        readable_versions=meta.readable_versions,
        aliases=meta.aliases,
        sub_kinds=tuple(key for key, _, _ in meta.variants),
        tracks_first_action=True,
        reference_answer=_reference_answer,
        debug_details=_debug_details,
        ai_context=_ai_context,
        card=FamilyCard(
            title=meta.title,
            description=meta.description,
            weight=meta.default_weight,
            variants={key: Variant(title, description) for key, title, description in meta.variants},
        ),
    )


class PluginManager:
    """Управление жизненным циклом подключаемых плагинов в каталоге."""

    def __init__(
        self,
        plugins_dir: str | Path | None = None,
        *,
        timeout_seconds: float = DEFAULT_PLUGIN_TIMEOUT_SECONDS,
        isolated: bool = False,
    ) -> None:
        self.plugins_dir = Path(plugins_dir).resolve() if plugins_dir else None
        self.timeout_seconds = timeout_seconds
        self.isolated = isolated
        self._lock = RLock()
        self.loaded: dict[str, LoadedPlugin] = {}
        self.rejected: dict[str, PluginValidationReport] = {}

    def sync_directory(self) -> dict[str, Any]:
        """Просканировать каталог плагинов, проверить и подключить совместимые."""
        with self._lock:
            return self._sync_directory()

    def _sync_directory(self) -> dict[str, Any]:
        candidates = {}
        failures = {}
        if self.plugins_dir is None:
            return self.status()
        if not self.plugins_dir.is_dir():
            self.rejected = {'directory': rejected('directory', 'Plugin directory unavailable')[1]}
            return self.status()

        for file_path in sorted(self.plugins_dir.glob('*.py')):
            if file_path.name.startswith('_'):
                continue
            try:
                if file_path.is_symlink() or not file_path.is_file():
                    raise ValueError('Plugin must be a regular file in the plugin directory.')
                with file_path.open('rb') as stream:
                    data = stream.read(MAX_SOURCE + 1)
                if len(data) > MAX_SOURCE:
                    raise ValueError('Plugin source exceeds the size limit.')
                loaded, report = self.validate_source(data.decode('utf-8'), file_path.name, file_path)
            except (OSError, ValueError) as error:
                loaded, report = rejected(file_path.name, str(error))
            if loaded is None or not report.passed:
                failures[file_path.name] = report
                logger.warning(
                    'Плагин %s отклонён при подключении: %s',
                    file_path.name,
                    report.errors[0].message if report.errors else 'unknown error',
                )
                continue
            if loaded.meta.name in BUILTIN_FAMILIES or loaded.meta.name in candidates:
                logger.warning('Конфликт имени плагина %s (%s)', loaded.meta.name, file_path.name)
                failures[file_path.name] = rejected(file_path.name, 'Duplicate family name')[1]
                continue
            candidates[loaded.meta.name] = loaded

        for key, previous in self.loaded.items():
            current = candidates.get(key)
            if current is None or current.plugin.source != previous.plugin.source:
                failures[key] = rejected(
                    key, 'Active plugin changed or missing. Keeping the current set until restart.'
                )[1]
        self.rejected = failures
        if failures and self.loaded:
            return self.status()
        families = [
            plugin_to_family(item, timeout_seconds=self.timeout_seconds) for item in candidates.values()
        ]
        for family in families:
            register_family(family)
            loaded = candidates[family.key]
            logger.info(
                'Подключён плагин %s v%s (SiriusGate Toolkit %s)',
                loaded.meta.name,
                loaded.meta.version,
                loaded.meta.toolkit_version,
            )

        self.loaded = candidates
        return self.status()

    def validate_source(self, source: str, name: str, path: Path | None = None):
        isolated = self.isolated or path is None or not is_bundled(source, name)
        return load_process_plugin(source, name, self.timeout_seconds, isolated, path)

    def unload_all(self) -> None:
        """Снять с регистрации все плагины, подключённые этим менеджером."""
        for key in list(self.loaded):
            unregister_family(key)
        self.loaded.clear()
        self.rejected.clear()

    def status(self) -> dict[str, Any]:
        return {
            'toolkit_version': TOOLKIT_VERSION,
            'plugins_dir': str(self.plugins_dir) if self.plugins_dir else None,
            'loaded': [
                {
                    'name': item.meta.name,
                    'title': item.meta.title,
                    'version': item.meta.version,
                    'author': item.meta.author,
                    'description': item.meta.description,
                    'toolkit_version': item.meta.toolkit_version,
                    'source_file': item.source_path.name if item.source_path else None,
                    'report': item.report.to_dict(),
                }
                for item in self.loaded.values()
            ],
            'rejected': [
                {'source_file': filename, 'report': report.to_dict()}
                for filename, report in self.rejected.items()
            ],
        }
