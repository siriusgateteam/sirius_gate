"""Изолированный запуск функций плагина с контролем времени и детерминированным RNG."""

from __future__ import annotations

import hashlib
import queue
import random
import threading
from collections.abc import Callable
from typing import TypeVar

Result = TypeVar('Result')

DEFAULT_PLUGIN_TIMEOUT_SECONDS = 2.0


class PluginTimeoutError(TimeoutError):
    """Функция плагина превысила допустимый лимит времени выполнения."""


def make_rng(seed: int, salt: str = '') -> random.Random:
    """Создать детерминированный генератор случайных чисел на основе seed ядра."""
    material = f'sirius-gate-toolkit:{seed}:{salt}'.encode()
    digest = hashlib.sha256(material).digest()
    derived = int.from_bytes(digest[:8], byteorder='big')
    return random.Random(derived)


def run_with_timeout(
    fn: Callable[[], Result],
    *,
    timeout_seconds: float = DEFAULT_PLUGIN_TIMEOUT_SECONDS,
    label: str = 'plugin',
) -> Result:
    """Выполнить функцию плагина с ограничением по времени (безопасно для рабочих потоков FastAPI)."""
    if timeout_seconds <= 0:
        raise ValueError('timeout_seconds must be positive')

    result_box: queue.Queue[tuple[bool, object]] = queue.Queue(maxsize=1)

    def _runner() -> None:
        try:
            value = fn()
        except BaseException as exc:  # noqa: BLE001
            result_box.put((False, exc))
        else:
            result_box.put((True, value))

    worker = threading.Thread(target=_runner, name=f'sg-plugin-{label}', daemon=True)
    worker.start()
    worker.join(timeout=timeout_seconds)
    if worker.is_alive():
        raise PluginTimeoutError(
            f'Функция плагина ({label}) превысила лимит времени ({timeout_seconds:.2f} с).'
        )

    ok, payload = result_box.get_nowait()
    if not ok:
        assert isinstance(payload, BaseException)
        raise payload
    return payload  # type: ignore[return-value]
