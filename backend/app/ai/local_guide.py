"""Встроенный подсказчик без внешней модели: наводящие вопросы по лестнице идей плагина."""

from __future__ import annotations

import json
import re

from .provider import ProviderRequest, ProviderResult

# Порядок важен: берётся первая подошедшая категория.
_CATEGORIES: tuple[tuple[str, str], ...] = (
    ('answer', r'ответ|реши (за|задач)|куда (ставить|поставить)|какие узлы|дай расстановк|подскажи расстановк'),
    ('check', r'правильно ли|верно ли|проверь|я думаю|у меня получ|может быть,? что'),
    ('optimize', r'дешев|миним|стоим|оптим|цен[аыу]'),
    ('model', r'сигнал|склад|сумм|остат|модул|порядок|чётн|четн|дважды'),
    ('method', r'с чего|как (решать|решить|подойти)|метод|идея|уравнен|систем|неизвестн|перебор|застрял|не понимаю'),
    ('geometry', r'покрыва|зон|сектор|радиус|угол|расстоян|точк|узел|узл'),
)

LABELS = {
    'geometry': 'разбирает геометрию зон',
    'model': 'выясняет, как складываются сигналы',
    'method': 'ищет метод решения',
    'optimize': 'ищет самое дешёвое решение',
    'check': 'проверяет свою гипотезу',
    'answer': 'просит готовый ответ',
    'other': 'другое',
}


def classify(message: str) -> str:
    text = message.casefold()
    for category, pattern in _CATEGORIES:
        if re.search(pattern, text):
            return category
    return 'other'


def _gate_steps(context_text: str) -> list[str]:
    try:
        return list(json.loads(context_text)['visibleState']['tutorNotes']['steps'])
    except (ValueError, KeyError, TypeError):
        return []


class LocalGuideProvider:
    def generate(self, request: ProviderRequest) -> ProviderResult:
        try:
            ladder = json.loads(request.context_text)['visibleState']['tutorNotes']['ladder']
        except (ValueError, KeyError, TypeError):
            ladder = {}
        category = classify(request.user_message)
        gate_steps = _gate_steps(request.context_text)
        if gate_steps and category != 'answer':
            # Многоэтапные задачи: следующая ещё не показанная подсказка текущего этапа.
            shown = {m.content for m in request.history if m.role == 'assistant'}
            text = next((step for step in gate_steps if step not in shown), gate_steps[-1])
            return ProviderResult(text=text, model_version='local-guide', finish_reason='stop', latency_ms=0)
        if gate_steps:
            ladder = {'answer': ['Расстановку я не назову. Спросите о тайне этих врат, и я дам подсказку.']}
        steps = ladder.get(category) or []
        if steps:
            asked = sum(1 for m in request.history if m.role == 'user' and classify(m.content) == category)
            text = steps[min(asked, len(steps) - 1)]
        else:
            text = (
                'Расскажите подробнее: что вы уже проверили, что получилось и на каком шаге застряли? '
                'Можно спросить о зонах, о сложении сигналов, о методе или о стоимости.'
            )
        return ProviderResult(text=text, model_version='local-guide', finish_reason='stop', latency_ms=0)

    def close(self) -> None:
        return None
