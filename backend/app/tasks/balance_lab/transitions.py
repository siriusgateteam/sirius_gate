"""Pure, idempotent participant actions on ``balance_lab`` tasks: apply_op, undo, reset."""

from __future__ import annotations

from copy import deepcopy

from app.task_support.family import State, Transition

from . import coupled
from .common import MOBILE_BALANCE, SMOOTHIE_MIX, state_key
from .mobile import compute_torques
from .operations import apply_operation, find_operation, is_goal_reached
from .smoothie import current_mix_percentages

Outcome = tuple[bool, str, str]


def _normalized_action(
    action_type: str, op_id: str | None, client_action_id: str
) -> tuple[str, str, str, str]:
    normalized_type = action_type.strip().casefold()
    if normalized_type not in {'apply_op', 'undo', 'reset'}:
        raise ValueError('Balance action_type must be apply_op, undo, or reset')
    normalized_op = (op_id or '').strip()
    if normalized_type == 'apply_op' and not normalized_op:
        raise ValueError('apply_op requires op_id')
    normalized_input = f'apply_op:{normalized_op}' if normalized_type == 'apply_op' else normalized_type
    action_id = client_action_id.strip()
    if not action_id:
        raise ValueError('client_action_id must not be empty')
    return normalized_type, normalized_op, normalized_input, action_id


def _replayed(
    previous: State, normalized_input: str, public_state: State, private_state: State
) -> Transition:
    if previous['normalized_input'] != normalized_input:
        raise ValueError('client_action_id was reused with another action')
    return Transition(
        public_state=public_state,
        private_state=private_state,
        accepted=bool(previous['accepted']),
        completed=False,
        reason=str(previous['reason']),
        message=str(previous['message']),
        normalized_input=normalized_input,
    )


def _apply(public_state: State, private_state: State, op_id: str) -> Outcome:
    operation = find_operation(public_state, op_id)
    if operation is None:
        return False, 'unknown_operation', 'Операция не распознана. Состояние не изменилось.'
    result = apply_operation(
        sub_kind=str(private_state['sub_kind']),
        state=private_state['current'],
        operation=operation,
        public_state=public_state,
    )
    if result is None:
        return False, 'operation_unavailable', 'Операция сейчас неприменима. Состояние не изменилось.'
    if result == private_state['current']:
        return False, 'no_effect', 'Операция не меняет состояние.'
    interaction = private_state['interaction']
    private_state['history'].append(deepcopy(private_state['current']))
    private_state['current'] = result
    interaction['apply_count'] = int(interaction['apply_count']) + 1
    result_key = state_key(result)
    if result_key in interaction['visited_state_keys']:
        interaction['revisited_count'] = int(interaction['revisited_count']) + 1
    else:
        interaction['visited_state_keys'].append(result_key)
    return True, 'applied', 'Операция применена.'


def _undo(private_state: State) -> Outcome:
    if not private_state['history']:
        return False, 'nothing_to_undo', 'Отменять нечего. Состояние не изменилось.'
    interaction = private_state['interaction']
    private_state['current'] = private_state['history'].pop()
    interaction['undo_count'] = int(interaction['undo_count']) + 1
    return True, 'undone', 'Последняя операция отменена.'


def _reset(private_state: State) -> Outcome:
    if private_state['current'] == private_state['start']:
        return False, 'already_at_start', 'Задача уже находится в начальном состоянии.'
    interaction = private_state['interaction']
    private_state['current'] = deepcopy(private_state['start'])
    private_state['history'] = []
    interaction['reset_count'] = int(interaction['reset_count']) + 1
    return True, 'reset', 'Состояние возвращено в начало.'


def _refresh_dynamic_states(public_state: State, private_state: State) -> None:
    sub_kind = str(private_state['sub_kind'])
    public_state['current'] = deepcopy(private_state['current'])
    public_state['steps_taken'] = len(private_state['history'])
    private_state['goal_reached'] = is_goal_reached(
        sub_kind=sub_kind,
        state=private_state['current'],
        target=private_state['target'],
        container=private_state,
    )
    if private_state.get('model') == coupled.MODEL:
        node = coupled.key(sub_kind, private_state['current'])
        public_state['unavailable_ops'] = coupled.unavailable(sub_kind, node, private_state)
        if sub_kind == SMOOTHIE_MIX:
            public_state['current'] = {}
            public_state['current_mix'] = coupled.percentages(node)
        else:
            fixed, movable = coupled.effective_weights(private_state['current'], private_state)
            public_state.update(fixed_weights=fixed, movable_weights=movable,
                                torques=list(coupled.torque(node, private_state)))
    elif sub_kind == SMOOTHIE_MIX:
        public_state['current_mix'] = current_mix_percentages(private_state['current'], public_state)
    elif sub_kind == MOBILE_BALANCE:
        public_state['torques'] = compute_torques(private_state['current'], public_state)


def transition_balance_action(
    *,
    action_type: str,
    public_state: State,
    private_state: State,
    client_action_id: str,
    op_id: str | None = None,
    first_action_latency_ms: int | None = None,
) -> Transition:
    kind, normalized_op, normalized_input, action_id = _normalized_action(
        action_type, op_id, client_action_id
    )
    next_public = deepcopy(public_state)
    next_private = deepcopy(private_state)
    interaction = next_private['interaction']
    processed = interaction['processed_actions']
    previous = processed.get(action_id)
    if previous is not None:
        return _replayed(previous, normalized_input, next_public, next_private)
    if interaction['first_action_latency_ms'] is None and first_action_latency_ms is not None:
        interaction['first_action_latency_ms'] = max(0, int(first_action_latency_ms))

    if kind == 'apply_op':
        accepted, reason, message = _apply(next_public, next_private, normalized_op)
    elif kind == 'undo':
        accepted, reason, message = _undo(next_private)
    else:
        accepted, reason, message = _reset(next_private)

    processed[action_id] = {
        'normalized_input': normalized_input,
        'accepted': accepted,
        'reason': reason,
        'message': message,
    }
    _refresh_dynamic_states(next_public, next_private)
    return Transition(
        public_state=next_public,
        private_state=next_private,
        accepted=accepted,
        completed=False,
        reason=reason,
        message=message,
        normalized_input=normalized_input,
    )