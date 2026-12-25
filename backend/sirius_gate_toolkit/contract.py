"""Контракт подключаемого плагина среды SiriusGate Toolkit."""

from __future__ import annotations

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from .primitives import SceneDescriptor

TOOLKIT_VERSION = '1.0'
MIN_DIFFICULTY = 1
MAX_DIFFICULTY = 5

State = dict[str, Any]


@dataclass(frozen=True)
class PluginMeta:
    """Метаданные плагина согласно ТЗ SiriusGate Toolkit."""

    name: str
    title: str
    version: str
    author: str
    description: str
    toolkit_version: str = TOOLKIT_VERSION
    readable_versions: tuple[str, ...] = ()
    default_weight: int = 10
    aliases: tuple[str, ...] = ()
    variants: tuple[tuple[str, str, str], ...] = ()


@dataclass(frozen=True)
class GeneratedVariant:
    """Сгенерированный вариант задачи: открытое и скрытое состояния."""

    prompt: str
    public_state: State
    private_state: State
    response_hint: str = '/answer done'


@dataclass(frozen=True)
class VariantValidation:
    """Результат проверки корректности сгенерированного варианта."""

    valid: bool
    reason: str = 'ok'
    metrics: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AnswerCheckResult:
    """Результат автоматической проверки ответа участника."""

    correct: bool
    continuous_score: float
    feedback: str
    reason: str = 'checked'
    should_finalize: bool = True
    efficient: bool | None = None
    metrics: dict[str, Any] = field(default_factory=dict)

    def to_evaluation_dict(self) -> State:
        payload: State = {
            'correct': bool(self.correct),
            'continuous_score': min(1.0, max(0.0, float(self.continuous_score))),
            'feedback': self.feedback,
            'reason': self.reason,
            'should_finalize': bool(self.should_finalize),
        }
        if self.efficient is not None:
            payload['efficient'] = bool(self.efficient)
        payload.update(self.metrics)
        return payload


@dataclass(frozen=True)
class PluginActionResult:
    """Результат интерактивного действия пользователя (включая drag-and-drop)."""

    public_state: State
    private_state: State
    accepted: bool
    reason: str
    message: str
    normalized_input: str = ''
    completed: bool = False
    evaluation: AnswerCheckResult | None = None


class TaskPlugin(ABC):
    """Базовый класс однофайлового плагина задачи SiriusGate Toolkit."""

    meta: PluginMeta

    @abstractmethod
    def generate_variant(self, difficulty: int, rng: random.Random, context: State) -> GeneratedVariant:
        """Сгенерировать вариант задачи для уровня сложности 1..5 с переданным RNG."""

    @abstractmethod
    def validate_variant(self, variant: GeneratedVariant, difficulty: int) -> VariantValidation:
        """Проверить корректность варианта (существование и единственность решения и т. п.)."""

    @abstractmethod
    def check_answer(self, answer: str, private_state: State, public_state: State) -> AnswerCheckResult:
        """Автоматически проверить ответ участника."""

    @abstractmethod
    def get_display(self, public_state: State) -> SceneDescriptor:
        """Вернуть декларативный дескриптор отображения сцены через примитивы toolkit."""

    @abstractmethod
    def get_model_context(self, public_state: State) -> State:
        """Сформировать видимый контекст задачи для языковой модели без скрытых данных."""

    def apply_action(
        self, action_type: str, payload: State, public_state: State, private_state: State
    ) -> PluginActionResult:
        """Обработать ход участника (drag-and-drop, apply_op, undo, reset)."""
        return PluginActionResult(
            public_state=public_state,
            private_state=private_state,
            accepted=False,
            reason='action_not_supported',
            message=f'Действие {action_type!r} не поддерживается этим плагином.',
        )

    def reference_answer(self, private_state: State) -> tuple[str, list[str]]:
        """Эталонный ответ и последовательность команд для песочницы организатора."""
        return ('', [])

    def debug_details(self, private_state: State) -> list[str]:
        """Диагностическая справка по варианту для песочницы организатора."""
        return []
