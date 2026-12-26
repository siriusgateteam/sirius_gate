"""Shared constants, seeding and state skeletons of the ``balance_lab`` task family."""

from __future__ import annotations

import hashlib
import json
import random
from copy import deepcopy
from typing import Any

from app.task_support.family import MAX_DIFFICULTY, MIN_DIFFICULTY, State

FAMILY_KEY = 'balance_lab'
GENERATOR_VERSION = 'balance-lab-v3'
READABLE_VERSIONS: tuple[str, ...] = ('balance-lab-v1', 'balance-lab-v2')
REACHABLE_SHARE = 0.5
BALANCE_PANEL_KIND = 'balance_panel'

SMOOTHIE_MIX = 'smoothie_mix'
MOBILE_BALANCE = 'mobile_balance'
SUB_KINDS = (SMOOTHIE_MIX, MOBILE_BALANCE)

STEPS_SOFT_CAP = 24
MAX_GENERATION_ATTEMPTS = 256

Operation = dict[str, Any]


def checked_difficulty(value: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or not MIN_DIFFICULTY <= value <= MAX_DIFFICULTY:
        raise ValueError(f'Balance difficulty must be an integer from {MIN_DIFFICULTY} to {MAX_DIFFICULTY}')
    return value


def seeded_rng(seed: int, namespace: str) -> random.Random:
    digest = hashlib.sha256(f'{GENERATOR_VERSION}:{namespace}:{seed}'.encode('ascii')).digest()
    return random.Random(int.from_bytes(digest[:16], 'big'))


def is_reachable_seed(seed: int, sub_kind: str) -> bool:
    """Whether the target is reachable, decided independently of sub-kind selection."""

    return seeded_rng(seed, f'reachable:{sub_kind}').random() < REACHABLE_SHARE


def state_key(state: State) -> str:
    return json.dumps(state, sort_keys=True, separators=(',', ':'), ensure_ascii=True)


def operation(index: int, label: str, spec: State) -> Operation:
    return {'id': f'op{index + 1}', 'label': label, 'spec': spec}


def _initial_private(
    *,
    sub_kind: str,
    difficulty: int,
    start: State,
    target: State,
    witness: list[str] | None,
    certificate: State | None,
    extra_private: State,
) -> State:
    return {
        'family': FAMILY_KEY,
        'generator_version': GENERATOR_VERSION,
        'sub_kind': sub_kind,
        'difficulty': difficulty,
        'reachable': witness is not None,
        'start': deepcopy(start),
        'target': deepcopy(target),
        'current': deepcopy(start),
        'goal_reached': False,
        'witness': list(witness) if witness is not None else None,
        'min_len': len(witness) if witness is not None else None,
        'certificate': deepcopy(certificate),
        'history': [],
        'interaction': {
            'apply_count': 0,
            'undo_count': 0,
            'reset_count': 0,
            'revisited_count': 0,
            'visited_state_keys': [state_key(start)],
            'first_action_latency_ms': None,
            'processed_actions': {},
        },
        **deepcopy(extra_private),
    }


def _base_public(
    *, sub_kind: str, prompt: str, ops: list[Operation], start: State, target: State
) -> State:
    return {
        'kind': BALANCE_PANEL_KIND,
        'sub_kind': sub_kind,
        'prompt': prompt,
        'ops': deepcopy(ops),
        'start': deepcopy(start),
        'target': deepcopy(target),
        'current': deepcopy(start),
        'steps_soft_cap': STEPS_SOFT_CAP,
        'steps_taken': 0,
    }


def balance_task(
    *,
    sub_kind: str,
    prompt: str,
    difficulty: int,
    ops: list[Operation],
    start: State,
    target: State,
    witness: list[str] | None,
    certificate: State | None,
    extra_public: State,
    extra_private: State,
) -> tuple[State, State]:
    """Build consistent public and private state dictionaries for a generated task."""

    public = _base_public(sub_kind=sub_kind, prompt=prompt, ops=ops, start=start, target=target)
    public.update(deepcopy(extra_public))
    private = _initial_private(
        sub_kind=sub_kind,
        difficulty=difficulty,
        start=start,
        target=target,
        witness=witness,
        certificate=certificate,
        extra_private=extra_private,
    )
    return public, private