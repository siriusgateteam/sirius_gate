from __future__ import annotations

from copy import deepcopy

import pytest
from helpers import nested_keys

from app.tasks import derive_task_seed, generate_task
from app.tasks.balance_lab import (
    BALANCE_PANEL_KIND,
    FAMILY_KEY,
    GENERATOR_VERSION,
    MOBILE_BALANCE,
    SMOOTHIE_MIX,
    SUB_KINDS,
    evaluate_balance_answer,
    generate_balance_lab_task,
    shortest_witness,
    simulate_witness,
    telemetry_aggregates,
    transition_balance_action,
    validate_balance_instance,
    validate_unreachable_certificate,
)
from app.tasks.balance_lab.operations import is_goal_reached

FORBIDDEN_PUBLIC_KEYS = {
    'reachable',
    'witness',
    'min_len',
    'certificate',
    'history',
    'interaction',
    'processed_actions',
    'goal_reached',
}


def _first_seed(sub_kind: str, *, reachable: bool) -> int:
    for seed in range(20):
        public, private = generate_balance_lab_task(seed=seed, difficulty=3, sub_kind=sub_kind)
        assert public['sub_kind'] == sub_kind
        if private['reachable'] is reachable:
            return seed
    raise AssertionError('Reachability split must contain both classes')


@pytest.mark.parametrize('sub_kind', SUB_KINDS)
def test_generators_are_deterministic_private_and_solver_checked(sub_kind: str):
    for difficulty in range(1, 6):
        for seed in range(24):
            public, private = generate_balance_lab_task(seed=seed, difficulty=difficulty, sub_kind=sub_kind)
            repeated = generate_balance_lab_task(seed=seed, difficulty=difficulty, sub_kind=sub_kind)
            assert (public, private) == repeated
            assert public['sub_kind'] == sub_kind
            assert public['kind'] == BALANCE_PANEL_KIND
            assert public['current'] == public['start']
            assert private['family'] == FAMILY_KEY
            assert private['generator_version'] == GENERATOR_VERSION
            assert private['difficulty'] == difficulty
            assert nested_keys(public).isdisjoint(FORBIDDEN_PUBLIC_KEYS)
            assert validate_balance_instance(public_state=public, private_state=private)

            if private['reachable']:
                witness = shortest_witness(public_state=public, private_state=private)
                assert witness is not None
                assert len(witness) == private['min_len']
                final_state = simulate_witness(public_state=public, private_state=private)
                assert final_state is not None
                assert is_goal_reached(
                    sub_kind=sub_kind,
                    state=final_state,
                    target=private['target'],
                    container=private,
                )
                assert private['certificate'] is None
            else:
                assert shortest_witness(public_state=public, private_state=private) is None
                assert validate_unreachable_certificate(public_state=public, private_state=private)


@pytest.mark.parametrize('sub_kind', SUB_KINDS)
def test_one_thousand_seeds_have_balanced_reachability(sub_kind: str):
    reachable_count = 0
    certificate_kinds: set[str] = set()
    for seed in range(1000):
        public, private = generate_balance_lab_task(seed=seed, difficulty=1 + seed % 5, sub_kind=sub_kind)
        reachable_count += int(private['reachable'])
        if not private['reachable']:
            certificate_kinds.add(private['certificate']['kind'])
            assert validate_unreachable_certificate(public_state=public, private_state=private)
        assert validate_balance_instance(public_state=public, private_state=private)
    assert 450 <= reachable_count <= 550
    assert certificate_kinds


def test_registry_route_mixes_reachable_and_unreachable_tasks():
    totals = dict.fromkeys(SUB_KINDS, 0)
    reachable = dict.fromkeys(SUB_KINDS, 0)
    for ordinal in range(1, 401):
        seed = derive_task_seed(20_261_225, ordinal, FAMILY_KEY, GENERATOR_VERSION)
        task = generate_task(
            family=FAMILY_KEY,
            generator_version=GENERATOR_VERSION,
            seed=seed,
            difficulty=1 + ordinal % 5,
        )
        sub_kind = task.private_state['sub_kind']
        totals[sub_kind] += 1
        reachable[sub_kind] += int(task.private_state['reachable'])
    for sub_kind, total in totals.items():
        assert total >= 150
        assert 0.35 <= reachable[sub_kind] / total <= 0.65


@pytest.mark.parametrize('sub_kind', SUB_KINDS)
def test_apply_undo_reset_contract_is_pure_and_idempotent(sub_kind: str):
    seed = _first_seed(sub_kind, reachable=True)
    public, private = generate_balance_lab_task(seed=seed, difficulty=3, sub_kind=sub_kind)
    original_public = deepcopy(public)
    original_private = deepcopy(private)
    first_op = private['witness'][0]

    applied = transition_balance_action(
        action_type='apply_op',
        op_id=first_op,
        client_action_id='act-1',
        first_action_latency_ms=510,
        public_state=public,
        private_state=private,
    )
    assert applied.accepted is True
    assert applied.private_state['current'] != private['current']
    assert public == original_public
    assert private == original_private

    replayed = transition_balance_action(
        action_type='apply_op',
        op_id=first_op,
        client_action_id='act-1',
        first_action_latency_ms=999,
        public_state=applied.public_state,
        private_state=applied.private_state,
    )
    assert replayed.public_state == applied.public_state
    assert replayed.private_state == applied.private_state

    with pytest.raises(ValueError, match='reused'):
        transition_balance_action(
            action_type='undo',
            client_action_id='act-1',
            public_state=applied.public_state,
            private_state=applied.private_state,
        )

    undone = transition_balance_action(
        action_type='undo',
        client_action_id='undo-1',
        public_state=applied.public_state,
        private_state=applied.private_state,
    )
    assert undone.accepted is True
    assert undone.private_state['current'] == private['start']


@pytest.mark.parametrize('sub_kind', SUB_KINDS)
def test_witness_then_done_and_impossible_verdicts(sub_kind: str):
    seed = _first_seed(sub_kind, reachable=True)
    public, private = generate_balance_lab_task(seed=seed, difficulty=3, sub_kind=sub_kind)

    early_done = evaluate_balance_answer(answer='done', private_state=private)
    assert early_done['accepted'] is False
    assert early_done['should_finalize'] is False

    false_imp = evaluate_balance_answer(answer='impossible', private_state=private)
    assert false_imp['accepted'] is False
    assert false_imp['false_impossible'] is True
    assert false_imp['freeze_seconds'] == 15

    pub, priv = public, private
    for idx, op_id in enumerate(private['witness'], start=1):
        step = transition_balance_action(
            action_type='apply_op',
            op_id=op_id,
            client_action_id=f'solve-{idx}',
            first_action_latency_ms=300 if idx == 1 else None,
            public_state=pub,
            private_state=priv,
        )
        pub, priv = step.public_state, step.private_state

    done_eval = evaluate_balance_answer(answer='done', private_state=priv)
    assert done_eval['accepted'] is True
    assert done_eval['correct'] is True
    assert done_eval['continuous_score'] == 1.0
    assert telemetry_aggregates(priv)['len_ratio'] == 1.0

    unreach_seed = _first_seed(sub_kind, reachable=False)
    _upub, upriv = generate_balance_lab_task(seed=unreach_seed, difficulty=3, sub_kind=sub_kind)
    ok_imp = evaluate_balance_answer(answer='невозможно', private_state=upriv)
    assert ok_imp['accepted'] is True
    assert ok_imp['correct'] is True
    assert ok_imp['should_finalize'] is True

@pytest.mark.parametrize('difficulty', (3, 4, 5))
def test_coupled_mobile_requires_a_detour_and_impossibility_is_joint(difficulty):
    from app.tasks.balance_lab import coupled

    for reachable in (False, True):
        seed = next(seed for seed in range(100) if coupled.is_reachable_seed(seed, MOBILE_BALANCE) == reachable)
        public, private = generate_balance_lab_task(seed=seed, difficulty=difficulty, sub_kind=MOBILE_BALANCE)
        start = coupled.key(MOBILE_BALANCE, private['start'])
        graph = coupled.graph(MOBILE_BALANCE, start, private)
        values = {node: coupled.torque(node, private) for node in graph}
        if reachable:
            assert {'op3', 'op4'} <= set(private['witness'])
            if difficulty >= 4:
                assert not coupled.avoids_edge(start, private, private['min_len'], 1 if difficulty == 4 else None)

            def error(node):
                return sum(map(abs, values[node]))

            monotone = coupled.graph(MOBILE_BALANCE, start, private, error=error)
            assert all(values[node] != (0, 0) or len(path) > private['min_len'] for node, path in monotone.items())
        else:
            assert (0, 0) not in values.values()
            assert all(any(pair[index] == 0 for pair in values.values()) for index in (0, 1))
            assert validate_unreachable_certificate(public_state=public, private_state=private)


def test_coupled_smoothie_hides_units_and_checks_exact_goal():
    seed = _first_seed(SMOOTHIE_MIX, reachable=True)
    public, private = generate_balance_lab_task(seed=seed, difficulty=5, sub_kind=SMOOTHIE_MIX)
    assert 'units' not in nested_keys(public)
    assert 7 <= private['min_len'] <= 11
    first = private['witness'][0]
    result = transition_balance_action(
        action_type='apply_op', public_state=public, private_state=private, client_action_id='hide-units', op_id=first,
    )
    assert result.accepted
    assert 'units' not in nested_keys(result.public_state)
    assert result.public_state['current_mix'] != public['current_mix']


@pytest.mark.parametrize('tier', (1, 2, 3, 4, 5))
def test_smoothie_tiers_have_distinct_rules_and_verified_obstacles(tier):
    from app.tasks.balance_lab import coupled, smoothie_tiers

    types = [
        ['pour', 'pour', 'pour'], ['pour', 'pour', 'react'],
        ['pour', 'pour', 'react', 'react'], ['pour', 'pour', 'react', 'cyclic_shift'],
        ['pour', 'react', 'cyclic_shift', 'double'],
    ][tier - 1]
    for reachable in (False, True):
        seed = _first_seed(SMOOTHIE_MIX, reachable=reachable)
        public, private = generate_balance_lab_task(seed=seed, difficulty=tier, sub_kind=SMOOTHIE_MIX)
        assert [op['spec']['type'] for op in public['ops']] == types
        assert public['tier'] == tier and 'units' not in nested_keys(public)
        mix = public['target']['mix']
        assert all(type(value) is int for value in mix) and sum(mix) == 100
        start = tuple(private['start']['units'])
        paths = coupled.graph(SMOOTHIE_MIX, start, public)
        if not reachable:
            certificate = private['certificate']
            assert validate_unreachable_certificate(public_state=public, private_state=private)
            assert all(smoothie_tiers.distance(node, mix) for node in paths)
            if tier == 1:
                inputs = [start, *(op['spec']['delta'] for op in public['ops'])]
                for i, percent in enumerate(mix):
                    assert any(100 * node[i] < percent * sum(node) for node in inputs)
                    assert any(100 * node[i] > percent * sum(node) for node in inputs)
            if tier > 1:
                modulus = certificate['modulus']
                weights = certificate['weights']
                assert all(weight % modulus for weight in weights)
                assert len({weight % modulus for weight in weights}) > 1
                assert any(smoothie_tiers.distance(node, mix) <= 18 * sum(node) for node in paths)
            continue
        minimum = private['min_len']
        lower, upper = coupled.RANGES[SMOOTHIE_MIX][tier - 1]
        assert lower <= minimum <= upper
        if tier >= 3:
            assert smoothie_tiers.greedy_fails(start, public, mix)
        if tier == 3:
            assert smoothie_tiers.primitive(mix) not in paths
        required = {2: 'react', 4: 'cyclic_shift', 5: 'double'}.get(tier)
        if required:
            blocked = tuple(op['id'] for op in public['ops'] if op['spec']['type'] == required)
            reduced = coupled.graph(SMOOTHIE_MIX, start, public, blocked=blocked)
            assert all(len(path) > minimum or smoothie_tiers.distance(node, mix) for node, path in reduced.items())
        if tier == 5:
            result = transition_balance_action(
                action_type='apply_op', public_state=public, private_state=private,
                client_action_id='double', op_id='op4',
            )
            assert result.accepted
            assert result.public_state['current_mix'] == public['current_mix']
            assert result.private_state['current']['units'] == [2 * value for value in start]
