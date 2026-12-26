"""Operation dispatch and goal checks for ``balance_lab`` sub-kinds."""

from __future__ import annotations

from collections.abc import Callable

from app.task_support.family import State

from . import coupled
from .common import MOBILE_BALANCE, SMOOTHIE_MIX, Operation
from .mobile import apply_shift_weight, is_mobile_balanced
from .smoothie import apply_pour, is_smoothie_balanced

APPLY: dict[str, Callable[[State, State, State], State | None]] = {
    SMOOTHIE_MIX: apply_pour,
    MOBILE_BALANCE: apply_shift_weight,
}

GOAL_CHECK: dict[str, Callable[[State, State, State], bool]] = {
    SMOOTHIE_MIX: is_smoothie_balanced,
    MOBILE_BALANCE: is_mobile_balanced,
}


def find_operation(public_state: State, op_id: str) -> Operation | None:
    return next(
        (op for op in public_state.get('ops', []) if isinstance(op, dict) and op.get('id') == op_id),
        None,
    )


def apply_operation(
    *, sub_kind: str, state: State, operation: Operation, public_state: State
) -> State | None:
    if public_state.get('model') == coupled.MODEL:
        result = coupled.move(sub_kind, coupled.key(sub_kind, state), operation['spec'], public_state)
        return coupled.state_for(sub_kind, result) if result is not None else None
    apply = APPLY.get(sub_kind)
    if apply is None:
        raise ValueError(f'Unsupported balance sub-kind: {sub_kind!r}')
    return apply(state, operation['spec'], public_state)


def is_goal_reached(*, sub_kind: str, state: State, target: State, container: State) -> bool:
    if container.get('model') == coupled.MODEL:
        return coupled.goal(sub_kind, coupled.key(sub_kind, state), target, container)
    check = GOAL_CHECK.get(sub_kind)
    if check is None:
        raise ValueError(f'Unsupported balance sub-kind: {sub_kind!r}')
    return check(state, target, container)