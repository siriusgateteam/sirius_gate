"""Catalog families for weights and recipes, with shared Balance Lab mechanics."""

from dataclasses import replace

from app.task_support.family import FamilyCard, State, TaskFamily, Transition, Variant

from . import FAMILY as LEGACY
from .common import MOBILE_BALANCE
from .mobile import generate_mobile_balance_task
from .smoothie import generate_smoothie_mix_task

SEAL = 'balance_seal'


def _seal_family(version: str | None = None) -> TaskFamily:
    from app.tasks.registry import family_for

    return family_for(SEAL, version)


def _generate_weights(seed: int, difficulty: int, context: State) -> tuple[State, State]:
    from app.tasks.registry import FAMILIES

    available = (MOBILE_BALANCE, SEAL) if SEAL in FAMILIES else (MOBILE_BALANCE,)
    options = context.get('sub_kinds') or available
    variant = options[seed % len(options)]
    if variant == MOBILE_BALANCE:
        return generate_mobile_balance_task(seed=seed, difficulty=difficulty)
    if variant != SEAL or SEAL not in FAMILIES:
        raise ValueError(f'Unsupported weights variant: {variant!r}')
    seal = _seal_family()
    public, private = seal.generate(seed, difficulty, context)
    return dict(public, sub_kind=SEAL), dict(private, sub_kind=SEAL, seal_version=seal.version)


def _implementation(state: State) -> TaskFamily:
    if state.get('sub_kind') == SEAL:
        return _seal_family(state.get('seal_version'))
    return LEGACY


def _evaluate(answer: str, private: State) -> State:
    return _implementation(private).evaluate(answer, private)


def _action(name: str):
    def apply(payload: State, public: State, private: State) -> Transition:
        implementation = _implementation(private)
        action = implementation.actions.get(name)
        if action is None:
            return Transition(public, private, False, 'unsupported_action', 'Действие недоступно.')
        result = action(payload, public, private)
        if implementation.key != SEAL:
            return result
        return replace(
            result,
            public_state=dict(result.public_state, sub_kind=SEAL),
            private_state=dict(result.private_state, sub_kind=SEAL, seal_version=private['seal_version']),
        )

    return apply


def _reference(private: State) -> tuple[str, list[str]]:
    handler = _implementation(private).reference_answer
    return handler(private) if handler else ('', [])


def _details(private: State) -> list[str]:
    handler = _implementation(private).debug_details
    return handler(private) if handler else []


def _context(public: State) -> State:
    handler = _implementation(public).ai_context
    return handler(public) if handler else {}


def _generate_smoothie(seed: int, difficulty: int, _context: State) -> tuple[State, State]:
    return generate_smoothie_mix_task(seed=seed, difficulty=difficulty)


WEIGHTS = TaskFamily(
    key='weights_lab',
    version='weights-lab-v1',
    card=FamilyCard(
        title='Весы и равновесие',
        description='Выведите правило печати на весах или уравновесьте подвесной мобиль.',
        variants={
            SEAL: Variant('Печать на весах', requires_family=SEAL),
            MOBILE_BALANCE: Variant('Подвесной мобиль'),
        },
    ),
    sub_kinds=(SEAL, MOBILE_BALANCE),
    generate=_generate_weights,
    evaluate=_evaluate,
    actions={name: _action(name) for name in ('apply_op', 'undo', 'reset', 'probe', 'hint')},
    tracks_first_action=True,
    reference_answer=_reference,
    debug_details=_details,
    ai_context=_context,
)


SMOOTHIE = replace(
    LEGACY,
    key='smoothie_lab',
    card=FamilyCard(
        title='Секретный смузи',
        description='Подберите пропорции порций, чтобы получить заданный состав.',
        skin='balance_panel',
    ),
    generate=_generate_smoothie,
    sub_kinds=(),
    aliases=(),
)
