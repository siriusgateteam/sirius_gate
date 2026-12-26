"""Exact solvers and self-checks of generated ``balance_lab`` instances."""

from __future__ import annotations

from collections.abc import Callable
from copy import deepcopy

from app.task_support.family import State

from . import coupled
from .common import MOBILE_BALANCE, SMOOTHIE_MIX
from .mobile import shortest_mobile_witness, torque_gcd_separates, torque_range_separates
from .operations import apply_operation, find_operation, is_goal_reached
from .smoothie import hyperplane_separates, shortest_smoothie_witness

CERTIFICATE_CHECKS: dict[str, Callable[[State, State, State, State], bool]] = {
    'separating_hyperplane': hyperplane_separates,
    'torque_gcd_invariant': torque_gcd_separates,
    'torque_range_bound': torque_range_separates,
}


def simulate_witness(*, public_state: State, private_state: State) -> State | None:
    witness = private_state.get('witness')
    if not isinstance(witness, list):
        return None
    state = deepcopy(private_state['start'])
    sub_kind = str(private_state['sub_kind'])
    for op_id in witness:
        op = find_operation(public_state, str(op_id))
        if op is None:
            return None
        result = apply_operation(sub_kind=sub_kind, state=state, operation=op, public_state=public_state)
        if result is None:
            return None
        state = result
    return state


def shortest_witness(*, public_state: State, private_state: State | None = None) -> list[str] | None:
    if public_state.get('model') == coupled.MODEL:
        config = private_state if private_state is not None else public_state
        kind = config['sub_kind']
        return coupled.shortest(kind, coupled.key(kind, config['start']), config['target'], config)
    sub_kind = str(public_state['sub_kind'])
    if sub_kind == SMOOTHIE_MIX:
        return shortest_smoothie_witness(public_state)
    if sub_kind == MOBILE_BALANCE:
        return shortest_mobile_witness(public_state)
    raise ValueError(f'Unsupported balance sub-kind: {sub_kind!r}')


def validate_unreachable_certificate(*, public_state: State, private_state: State) -> bool:
    certificate = private_state.get('certificate')
    if private_state.get('reachable') is not False or not isinstance(certificate, dict):
        return False
    kind = certificate.get('kind')
    if private_state.get('model') == coupled.MODEL:
        sub_kind = private_state['sub_kind']
        start = coupled.key(sub_kind, private_state['start'])
        if sub_kind == SMOOTHIE_MIX:
            if 'tier' in private_state:
                from .smoothie_tiers import check_certificate

                return check_certificate(certificate, start, private_state['target'], public_state)
            a, b, _ = private_state['target']['ratio']
            return (kind == 'portion_difference' and start[0] != start[1] and a == b
                    and all(op['spec']['delta'][0] == op['spec']['delta'][1] for op in public_state['ops']))
        if kind == 'mobile_divisibility':
            return coupled.division_obstacle(private_state)
        return kind == 'hook_parity' and coupled.parity_obstacle(start, private_state)
    check = CERTIFICATE_CHECKS.get(kind) if isinstance(kind, str) else None
    if check is None:
        return False
    return check(certificate, private_state['start'], private_state['target'], public_state)


def validate_balance_instance(*, public_state: State, private_state: State) -> bool:
    sub_kind = str(private_state.get('sub_kind', ''))
    if public_state.get('sub_kind') != sub_kind:
        return False
    if not (sub_kind == SMOOTHIE_MIX and public_state.get('model') == coupled.MODEL) and public_state.get('start') != private_state.get('start'):
        return False
    if public_state.get('target') != private_state.get('target'):
        return False
    if is_goal_reached(
        sub_kind=sub_kind,
        state=private_state['start'],
        target=private_state['target'],
        container=private_state,
    ):
        return False

    if private_state.get('reachable'):
        witness = private_state.get('witness')
        exact = shortest_witness(public_state=public_state, private_state=private_state)
        final_state = simulate_witness(public_state=public_state, private_state=private_state)
        return (
            isinstance(witness, list)
            and len(witness) == private_state.get('min_len')
            and len(witness) >= 2
            and exact is not None
            and len(exact) == len(witness)
            and final_state is not None
            and is_goal_reached(
                sub_kind=sub_kind,
                state=final_state,
                target=private_state['target'],
                container=private_state,
            )
            and private_state.get('certificate') is None
        )

    return (
        private_state.get('witness') is None
        and private_state.get('min_len') is None
        and shortest_witness(public_state=public_state, private_state=private_state) is None
        and validate_unreachable_certificate(public_state=public_state, private_state=private_state)
    )