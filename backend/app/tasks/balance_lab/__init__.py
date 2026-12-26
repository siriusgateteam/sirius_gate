"""Deterministic generators for the ``balance_lab`` task family (smoothie + SVG mobile)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.task_support.family import (
    FamilyCard,
    State,
    TaskFamily,
    Transition,
    Variant,
    latency_ms,
    optional_text,
    required_text,
)

from .common import (
    BALANCE_PANEL_KIND,
    FAMILY_KEY,
    GENERATOR_VERSION,
    MOBILE_BALANCE,
    REACHABLE_SHARE,
    READABLE_VERSIONS,
    SMOOTHIE_MIX,
    STEPS_SOFT_CAP,
    SUB_KINDS,
    Operation,
)
from . import coupled
from .evaluation import evaluate_balance_answer, telemetry_aggregates
from .transitions import transition_balance_action
from .validation import (
    shortest_witness,
    simulate_witness,
    validate_balance_instance,
    validate_unreachable_certificate,
)

__all__ = [
    'AI_VISIBLE_KEYS',
    'BALANCE_PANEL_KIND',
    'FAMILY',
    'FAMILY_KEY',
    'GENERATORS',
    'GENERATOR_VERSION',
    'MOBILE_BALANCE',
    'REACHABLE_SHARE',
    'READABLE_VERSIONS',
    'SMOOTHIE_MIX',
    'STEPS_SOFT_CAP',
    'SUB_KINDS',
    'Operation',
    'evaluate_balance_answer',
    'generate_balance_lab_task',
    'generate_mobile_balance_task',
    'generate_smoothie_mix_task',
    'shortest_witness',
    'simulate_witness',
    'telemetry_aggregates',
    'transition_balance_action',
    'validate_balance_instance',
    'validate_unreachable_certificate',
]

def generate_smoothie_mix_task(*, seed: int, difficulty: int) -> tuple[State, State]:
    return coupled.generate(SMOOTHIE_MIX, seed, difficulty)


def generate_mobile_balance_task(*, seed: int, difficulty: int) -> tuple[State, State]:
    return coupled.generate(MOBILE_BALANCE, seed, difficulty)



GENERATORS: dict[str, Callable[..., tuple[dict[str, Any], dict[str, Any]]]] = {
    SMOOTHIE_MIX: generate_smoothie_mix_task,
    MOBILE_BALANCE: generate_mobile_balance_task,
}


def generate_balance_lab_task(
    *, seed: int, difficulty: int, sub_kind: str | None = None
) -> tuple[dict[str, Any], dict[str, Any]]:
    selected = sub_kind or SUB_KINDS[seed % len(SUB_KINDS)]
    try:
        generator = GENERATORS[selected]
    except KeyError as error:
        raise ValueError(f'Unsupported balance sub-kind: {selected!r}') from error
    return generator(seed=seed, difficulty=difficulty)


AI_VISIBLE_KEYS = (
    'sub_kind',
    'ops',
    'start',
    'current',
    'target',
    'steps_soft_cap',
    'steps_taken',
    'fruits',
    'pitchers',
    'current_mix',
    'max_portions',
    'beams',
    'fixed_weights',
    'movable_weights',
    'torques',
)


def _generate(seed: int, difficulty: int, context: State) -> tuple[State, State]:
    configured = context.get('sub_kinds')
    candidates = (
        [item for item in configured if isinstance(item, str)] if isinstance(configured, list) else []
    )
    sub_kind = candidates[seed % len(candidates)] if candidates else None
    return generate_balance_lab_task(seed=seed, difficulty=difficulty, sub_kind=sub_kind)


def _action(action_type: str) -> Callable[[State, State, State], Transition]:
    def apply(payload: State, public_state: State, private_state: State) -> Transition:
        return transition_balance_action(
            action_type=action_type,
            public_state=public_state,
            private_state=private_state,
            client_action_id=required_text(
                payload, 'client_action_id', 'Balance action requires client_action_id'
            ),
            op_id=optional_text(payload, 'op_id', 'Balance op_id must be a string'),
            first_action_latency_ms=latency_ms(payload),
        )

    return apply


def _reference_answer(private_state: State) -> tuple[str, list[str]]:
    if not private_state.get('reachable'):
        return 'impossible', []
    commands = [f'/op {op_id}' for op_id in private_state.get('witness', [])]
    return 'done', commands


def _debug_details(private_state: State) -> list[str]:
    details = [f'Подвид: {private_state.get("sub_kind")}']
    if private_state.get('reachable'):
        details.append(
            f'Цель достижима, кратчайший путь ({private_state.get("min_len")} шагов): '
            + ' → '.join(private_state.get('witness', []))
        )
        return details
    certificate = private_state.get('certificate') or {}
    details.append('Цель недостижима; сертификат: ' + str(certificate.get('kind', certificate)))
    return details


def _ai_context(public_state: State) -> State:
    context = {key: public_state.get(key) for key in AI_VISIBLE_KEYS if key in public_state}
    if public_state.get('sub_kind') == SMOOTHIE_MIX:
        context = {key: public_state[key] for key in ('fruits', 'current_mix', 'target', 'ops', 'steps_taken', 'difficulty', 'tier')
                   if key in public_state}
        notes = {
            1: 'Сравнивай сочетания фруктов. Отдельные диапазоны процентов могут пересекаться, даже если рецепт за общей границей.',
            2: 'Перейди к абсолютным порциям и ищи сохраняющуюся комбинацию всех трёх фруктов.',
            3: 'Проценты допускают кратные объёмы. Проверь, что препятствие для минимального стакана действует и для других объёмов.',
            4: 'Проследи, как циклическая перестановка меняет остаток и сохраняет делимость.',
            5: 'Удвоение сохраняет видимые проценты, но даёт запас порций для следующей реакции.',
        }
        context['assistant_note'] = notes.get(public_state.get('tier'), notes[2])
    elif public_state.get('sub_kind') == MOBILE_BALANCE:
        context.pop('torques', None)
        context['assistant_note'] = (
            'Если ученик выравнивает балки по очереди, предложи записать два уравнения. '
            'Учти общий вес нижней ветки, делимость, обмен масс, переворот и чётность '
            'разности делений при совместном сдвиге.'
        )
    context['assistant_note'] = context.get('assistant_note', '') + (
        ' Давай одну наводку за раз. Не называй вердикт и не выдавай готовую последовательность команд.'
    )
    return context


FAMILY = TaskFamily(
    key=FAMILY_KEY,
    version=GENERATOR_VERSION,
    card=FamilyCard(
        title='Баланс и пропорции',
        description=(
            'Смешивание пропорций в смузи и равновесие подвесного мобиля: '
            'добейтесь точного баланса или докажите недостижимость.'
        ),
        weight=12,
        skin='balance_panel',
        variants={
            SMOOTHIE_MIX: Variant('Секретный смузи'),
            MOBILE_BALANCE: Variant('Подвесной мобиль'),
        },
    ),
    readable_versions=READABLE_VERSIONS,
    generate=_generate,
    evaluate=lambda answer, private_state: evaluate_balance_answer(
        answer=answer, private_state=private_state
    ),
    actions={name: _action(name) for name in ('apply_op', 'undo', 'reset')},
    aliases=('balance-lab',),
    sub_kinds=SUB_KINDS,
    tracks_first_action=True,
    reference_answer=_reference_answer,
    debug_details=_debug_details,
    ai_context=_ai_context,
)