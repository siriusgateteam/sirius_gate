"""mobile_balance: balance a 1- or 2-level hanging mobile by shifting weights."""

from __future__ import annotations

import itertools
import math
import random

from app.task_support.family import State

from .common import (
    MAX_GENERATION_ATTEMPTS,
    MOBILE_BALANCE,
    Operation,
    balance_task,
    checked_difficulty,
    is_reachable_seed,
    operation,
    seeded_rng,
)

MOBILE_DISTANCE_RANGES: dict[int, tuple[int, int]] = {
    1: (2, 4),
    2: (3, 5),
    3: (4, 7),
    4: (5, 9),
    5: (7, 12),
}

PROMPT_SINGLE = (
    'Подвесная перекладина перекошена. Сдвигайте подвижные грузы по делениям влево и вправо, '
    'чтобы выставить её строго горизонтально, или докажите, что равновесие недостижимо.'
)
PROMPT_DOUBLE = (
    'Двухуровневый мобиль перекошен: нижняя перекладина подвешена к верхней и тянет её вниз '
    'всем своим общим весом. Выставьте обе перекладины горизонтально или докажите, что это невозможно.'
)

GCD_PAIRS: tuple[tuple[int, int], ...] = (
    (2, 4),
    (2, 6),
    (4, 6),
    (3, 6),
    (2, 8),
    (4, 8),
    (3, 9),
)


def _beam_map(beams: list[State]) -> dict[str, State]:
    return {str(beam['id']): beam for beam in beams}


def _child_total_mass(beam_id: str, fixed_weights: list[State], movable_weights: list[State]) -> int:
    fixed = sum(int(w['mass']) for w in fixed_weights if w['beam'] == beam_id)
    movable = sum(int(w['mass']) for w in movable_weights if w['beam'] == beam_id)
    return fixed + movable


def _effective_fixed_torque(
    beam_id: str, beams: list[State], fixed_weights: list[State], movable_weights: list[State]
) -> int:
    torque = sum(int(w['mass']) * int(w['pos']) for w in fixed_weights if w['beam'] == beam_id)
    for child in beams:
        if child.get('parent_beam') == beam_id:
            child_mass = _child_total_mass(str(child['id']), fixed_weights, movable_weights)
            torque += child_mass * int(child['hook_pos'])
    return torque


def compute_torques(state: State, container: State) -> list[int]:
    positions = [int(value) for value in state['positions']]
    beams = container['beams']
    fixed_weights = container['fixed_weights']
    movable_weights = container['movable_weights']
    torques: list[int] = []
    for beam in beams:
        beam_id = str(beam['id'])
        base = _effective_fixed_torque(beam_id, beams, fixed_weights, movable_weights)
        mov = sum(
            int(w['mass']) * positions[idx]
            for idx, w in enumerate(movable_weights)
            if w['beam'] == beam_id
        )
        torques.append(base + mov)
    return torques


def is_mobile_balanced(state: State, _target: State, container: State) -> bool:
    return all(torque == 0 for torque in compute_torques(state, container))


def _decompose_torque(
    rng: random.Random,
    beam_id: str,
    half_span: int,
    target_torque: int,
    count: int,
    forbidden_slot: int | None = None,
) -> list[State] | None:
    slots = [pos for pos in range(-half_span, half_span + 1) if pos != 0 and pos != forbidden_slot]
    if count == 1:
        options = [
            (pos, target_torque // pos)
            for pos in slots
            if target_torque != 0 and target_torque % pos == 0 and 1 <= target_torque // pos <= 9
        ]
        if not options:
            return None
        pos, mass = rng.choice(options)
        return [{'beam': beam_id, 'pos': pos, 'mass': mass}]

    options2: list[tuple[int, int, int, int]] = []
    for idx, p1 in enumerate(slots):
        for p2 in slots[idx + 1 :]:
            for m1 in range(1, 10):
                rem = target_torque - p1 * m1
                if rem != 0 and rem % p2 == 0:
                    m2 = rem // p2
                    if 1 <= m2 <= 9:
                        options2.append((p1, m1, p2, m2))
    if not options2:
        return None
    p1, m1, p2, m2 = rng.choice(options2)
    return [
        {'beam': beam_id, 'pos': p1, 'mass': m1},
        {'beam': beam_id, 'pos': p2, 'mass': m2},
    ]


def _solve_beam(
    beam_id: str,
    half_span: int,
    effective_fixed: int,
    beam_movables: list[tuple[int, int]],
    start_positions: list[int],
) -> tuple[int, dict[int, int]] | None:
    """Return (min_l1_steps, {weight_index: goal_pos}) for one beam, or None."""

    best_dist: int | None = None
    best_assign: dict[int, int] | None = None
    slot_range = range(-half_span, half_span + 1)

    for combo in itertools.product(slot_range, repeat=len(beam_movables)):
        torque = effective_fixed + sum(
            mass * pos for (_idx, mass), pos in zip(beam_movables, combo, strict=True)
        )
        if torque != 0:
            continue
        dist = sum(
            abs(pos - start_positions[idx])
            for (idx, _mass), pos in zip(beam_movables, combo, strict=True)
        )
        if best_dist is None or dist < best_dist:
            best_dist = dist
            best_assign = {idx: pos for (idx, _mass), pos in zip(beam_movables, combo, strict=True)}
    if best_dist is None or best_assign is None:
        return None
    return best_dist, best_assign


def shortest_mobile_witness(public_state: State) -> list[str] | None:
    start_positions = [int(value) for value in public_state['start']['positions']]
    beams = public_state['beams']
    fixed_weights = public_state['fixed_weights']
    movable_weights = public_state['movable_weights']
    witness: list[str] = []

    for beam in beams:
        beam_id = str(beam['id'])
        half_span = int(beam['half_span'])
        eff_fixed = _effective_fixed_torque(beam_id, beams, fixed_weights, movable_weights)
        beam_movables = [
            (idx, int(w['mass']))
            for idx, w in enumerate(movable_weights)
            if w['beam'] == beam_id
        ]
        solved = _solve_beam(beam_id, half_span, eff_fixed, beam_movables, start_positions)
        if solved is None:
            return None
        _dist, goal_map = solved
        for idx, _mass in beam_movables:
            delta = goal_map[idx] - start_positions[idx]
            if delta < 0:
                witness.extend([f'op{2 * idx + 1}'] * (-delta))
            elif delta > 0:
                witness.extend([f'op{2 * idx + 2}'] * delta)
    return witness


def _shift_ops(movable_weights: list[State]) -> list[Operation]:
    ops: list[Operation] = []
    for idx, weight in enumerate(movable_weights):
        label = str(weight['label'])
        mass = int(weight['mass'])
        ops.append(
            operation(
                2 * idx,
                f'Груз {label} ({mass} кг) ←',
                {'kind': 'shift_weight', 'weight_index': idx, 'delta': -1},
            )
        )
        ops.append(
            operation(
                2 * idx + 1,
                f'Груз {label} ({mass} кг) →',
                {'kind': 'shift_weight', 'weight_index': idx, 'delta': 1},
            )
        )
    return ops


def _beam_specs_for_difficulty(rng: random.Random, difficulty: int) -> tuple[list[State], dict[str, int], dict[str, int]]:
    if difficulty == 1:
        beams = [{'id': 'b0', 'label': 'Перекладина', 'half_span': 3, 'parent_beam': None, 'hook_pos': None}]
        return beams, {'b0': 2}, {'b0': 1}
    if difficulty == 2:
        beams = [{'id': 'b0', 'label': 'Перекладина', 'half_span': 4, 'parent_beam': None, 'hook_pos': None}]
        return beams, {'b0': 2}, {'b0': 2}
    if difficulty == 3:
        hook = rng.choice((-2, -1, 1, 2))
        beams = [
            {'id': 'b0', 'label': 'Верхняя перекладина', 'half_span': 3, 'parent_beam': None, 'hook_pos': None},
            {'id': 'b1', 'label': 'Нижняя перекладина', 'half_span': 2, 'parent_beam': 'b0', 'hook_pos': hook},
        ]
        return beams, {'b0': 2, 'b1': 1}, {'b0': 1, 'b1': 1}
    hook = rng.choice((-3, -2, 2, 3))
    beams = [
        {'id': 'b0', 'label': 'Верхняя перекладина', 'half_span': 4, 'parent_beam': None, 'hook_pos': None},
        {'id': 'b1', 'label': 'Нижняя перекладина', 'half_span': 2, 'parent_beam': 'b0', 'hook_pos': hook},
    ]
    return beams, {'b0': 2, 'b1': 2}, {'b0': 1 if difficulty == 4 else 2, 'b1': 1}


def _pick_distinct_masses(rng: random.Random, count: int, low: int, high: int) -> list[int]:
    return rng.sample(range(low, high + 1), count)


def _generate_reachable(rng: random.Random, difficulty: int) -> tuple[list[State], list[State], list[State], list[int], list[str]]:
    min_dist, max_dist = MOBILE_DISTANCE_RANGES[difficulty]
    for _ in range(MAX_GENERATION_ATTEMPTS):
        beams, mov_counts, fix_counts = _beam_specs_for_difficulty(rng, difficulty)
        movable_weights: list[State] = []
        fixed_weights: list[State] = []
        goal_positions: list[int] = []
        letters = ['A', 'B', 'C', 'D']
        letter_cursor = 0
        failed = False

        # Сначала строим нижнюю перекладину (если есть), затем верхнюю.
        for beam in reversed(beams):
            beam_id = str(beam['id'])
            span = int(beam['half_span'])
            m_count = mov_counts[beam_id]
            f_count = fix_counts[beam_id]
            masses = _pick_distinct_masses(rng, m_count, 1 if beam_id == 'b1' else 2, 5 if beam_id == 'b1' else 7)
            beam_goals = [rng.randint(-span, span) for _ in range(m_count)]
            if all(pos == 0 for pos in beam_goals):
                beam_goals[0] = rng.choice((-1, 1))

            child_torque = 0
            hook_slot: int | None = None
            for child in beams:
                if child.get('parent_beam') == beam_id:
                    hook_slot = int(child['hook_pos'])
                    child_torque += _child_total_mass(str(child['id']), fixed_weights, movable_weights) * hook_slot

            mov_goal_torque = sum(m * p for m, p in zip(masses, beam_goals, strict=True))
            req_fixed = -(child_torque + mov_goal_torque)
            fixed = _decompose_torque(rng, beam_id, span, req_fixed, f_count, forbidden_slot=hook_slot)
            if fixed is None:
                failed = True
                break
            fixed_weights.extend(fixed)
            for mass, g_pos in zip(masses, beam_goals, strict=True):
                movable_weights.append({
                    'id': f'w{letter_cursor + 1}',
                    'label': letters[letter_cursor],
                    'beam': beam_id,
                    'mass': mass,
                })
                goal_positions.append(g_pos)
                letter_cursor += 1

        if failed:
            continue

        # Ставим порядок подвижных грузов сверху вниз (b0, затем b1) и переименовываем A, B, C, D.
        ordered = sorted(
            zip(movable_weights, goal_positions, strict=True),
            key=lambda item: 0 if item[0]['beam'] == 'b0' else 1,
        )
        movable_weights = [
            {**w, 'id': f'w{idx + 1}', 'label': letters[idx]}
            for idx, (w, _g) in enumerate(ordered)
        ]

        # Подбираем стартовые позиции, чтобы каждая перекладина была наклонена и кратчайший путь попадал в диапазон.
        b_map = _beam_map(beams)
        for _start_try in range(24):
            start_positions = [
                rng.randint(-int(b_map[str(w['beam'])]['half_span']), int(b_map[str(w['beam'])]['half_span']))
                for w in movable_weights
            ]
            container = {'beams': beams, 'fixed_weights': fixed_weights, 'movable_weights': movable_weights}
            torques = compute_torques({'positions': start_positions}, container)
            if any(t == 0 for t in torques):
                continue
            probe_public = {**container, 'start': {'positions': start_positions}}
            witness = shortest_mobile_witness(probe_public)
            if witness is not None and min_dist <= len(witness) <= max_dist:
                return beams, fixed_weights, movable_weights, start_positions, witness

    raise RuntimeError('Unable to generate reachable mobile balance task')


def _generate_unreachable(rng: random.Random, difficulty: int) -> tuple[list[State], list[State], list[State], list[int], State]:
    for _ in range(MAX_GENERATION_ATTEMPTS):
        beams, mov_counts, fix_counts = _beam_specs_for_difficulty(rng, difficulty)
        bad_beam_id = 'b0' if len(beams) == 1 else rng.choice(('b0', 'b1'))
        use_range_bound = difficulty == 1 and rng.random() < 0.45

        movable_weights: list[State] = []
        fixed_weights: list[State] = []
        letters = ['A', 'B', 'C', 'D']
        letter_cursor = 0
        certificate: State | None = None
        failed = False

        for beam in reversed(beams):
            beam_id = str(beam['id'])
            span = int(beam['half_span'])
            m_count = mov_counts[beam_id]
            f_count = fix_counts[beam_id]

            child_torque = 0
            hook_slot: int | None = None
            for child in beams:
                if child.get('parent_beam') == beam_id:
                    hook_slot = int(child['hook_pos'])
                    child_torque += _child_total_mass(str(child['id']), fixed_weights, movable_weights) * hook_slot

            if beam_id != bad_beam_id:
                masses = _pick_distinct_masses(rng, m_count, 1 if beam_id == 'b1' else 2, 4 if beam_id == 'b1' else 6)
                beam_goals = [rng.randint(-span, span) for _ in range(m_count)]
                req_fixed = -(child_torque + sum(m * p for m, p in zip(masses, beam_goals, strict=True)))
                fixed = _decompose_torque(rng, beam_id, span, req_fixed, f_count, forbidden_slot=hook_slot)
                if fixed is None:
                    failed = True
                    break
            elif use_range_bound:
                masses = _pick_distinct_masses(rng, m_count, 1, 3)
                max_mov = sum(masses) * span
                candidates_eff = [
                    val for val in range(-(max_mov + 8), max_mov + 9)
                    if abs(val) > max_mov
                ]
                rng.shuffle(candidates_eff)
                fixed = None
                chosen_eff = 0
                for eff in candidates_eff:
                    fixed = _decompose_torque(rng, beam_id, span, eff - child_torque, f_count, forbidden_slot=hook_slot)
                    if fixed is not None:
                        chosen_eff = eff
                        break
                if fixed is None:
                    failed = True
                    break
                certificate = {
                    'kind': 'torque_range_bound',
                    'beam': beam_id,
                    'effective_fixed_torque': chosen_eff,
                    'max_movable_torque': max_mov,
                }
            else:
                if m_count == 1:
                    masses = [rng.choice((2, 3, 4))]
                    divisor = masses[0]
                else:
                    pair = rng.choice(GCD_PAIRS[:4] if beam_id == 'b1' else GCD_PAIRS)
                    masses = list(pair)
                    divisor = math.gcd(*masses)
                max_mov = sum(masses) * span
                # Держим эффективный фиксированный момент строго внутри диапазона наклона, чтобы перекладина могла крениться в обе стороны.
                candidates_eff = [
                    val for val in range(-(max_mov - 1), max_mov)
                    if val != 0 and val % divisor != 0
                ]
                rng.shuffle(candidates_eff)
                fixed = None
                chosen_eff = 0
                for eff in candidates_eff:
                    fixed = _decompose_torque(rng, beam_id, span, eff - child_torque, f_count, forbidden_slot=hook_slot)
                    if fixed is not None:
                        chosen_eff = eff
                        break
                if fixed is None:
                    failed = True
                    break
                certificate = {
                    'kind': 'torque_gcd_invariant',
                    'beam': beam_id,
                    'gcd': divisor,
                    'effective_fixed_torque': chosen_eff,
                    'remainder': chosen_eff % divisor,
                }

            fixed_weights.extend(fixed)
            for mass in masses:
                movable_weights.append({
                    'id': f'w{letter_cursor + 1}',
                    'label': letters[letter_cursor],
                    'beam': beam_id,
                    'mass': mass,
                })
                letter_cursor += 1

        if failed or certificate is None:
            continue

        movable_weights.sort(key=lambda w: 0 if w['beam'] == 'b0' else 1)
        movable_weights = [
            {**w, 'id': f'w{idx + 1}', 'label': letters[idx]}
            for idx, w in enumerate(movable_weights)
        ]

        b_map = _beam_map(beams)
        container = {'beams': beams, 'fixed_weights': fixed_weights, 'movable_weights': movable_weights}
        for _ in range(16):
            start_positions = [
                rng.randint(-int(b_map[str(w['beam'])]['half_span']), int(b_map[str(w['beam'])]['half_span']))
                for w in movable_weights
            ]
            torques = compute_torques({'positions': start_positions}, container)
            if all(t != 0 for t in torques):
                return beams, fixed_weights, movable_weights, start_positions, certificate

    raise RuntimeError('Unable to generate unreachable mobile balance task')


def generate_mobile_balance_task(*, seed: int, difficulty: int) -> tuple[State, State]:
    difficulty = checked_difficulty(difficulty)
    rng = seeded_rng(seed, MOBILE_BALANCE)
    reachable = is_reachable_seed(seed, MOBILE_BALANCE)

    witness: list[str] | None = None
    certificate: State | None = None
    if reachable:
        beams, fixed_weights, movable_weights, start_positions, witness = _generate_reachable(rng, difficulty)
    else:
        beams, fixed_weights, movable_weights, start_positions, certificate = _generate_unreachable(rng, difficulty)

    start = {'positions': start_positions}
    target = {'torques': [0] * len(beams)}
    container = {'beams': beams, 'fixed_weights': fixed_weights, 'movable_weights': movable_weights}
    initial_torques = compute_torques(start, container)

    return balance_task(
        sub_kind=MOBILE_BALANCE,
        prompt=PROMPT_SINGLE if len(beams) == 1 else PROMPT_DOUBLE,
        difficulty=difficulty,
        ops=_shift_ops(movable_weights),
        start=start,
        target=target,
        witness=witness,
        certificate=certificate,
        extra_public={
            **container,
            'torques': initial_torques,
        },
        extra_private=container,
    )


def apply_shift_weight(state: State, spec: State, public_state: State) -> State | None:
    positions = [int(value) for value in state['positions']]
    index = int(spec['weight_index'])
    delta = int(spec['delta'])
    movable_weights = public_state['movable_weights']
    if not 0 <= index < len(positions):
        return None
    beam_id = str(movable_weights[index]['beam'])
    half_span = int(_beam_map(public_state['beams'])[beam_id]['half_span'])
    next_pos = positions[index] + delta
    if not -half_span <= next_pos <= half_span:
        return None
    positions[index] = next_pos
    return {'positions': positions}


def torque_gcd_separates(certificate: State, _start: State, _target: State, public_state: State) -> bool:
    beam_id = str(certificate.get('beam', ''))
    mov_masses = [int(w['mass']) for w in public_state['movable_weights'] if w['beam'] == beam_id]
    if not mov_masses:
        return False
    divisor = math.gcd(*mov_masses)
    eff_fixed = _effective_fixed_torque(
        beam_id, public_state['beams'], public_state['fixed_weights'], public_state['movable_weights']
    )
    return divisor > 1 and eff_fixed % divisor != 0


def torque_range_separates(certificate: State, _start: State, _target: State, public_state: State) -> bool:
    beam_id = str(certificate.get('beam', ''))
    b_map = _beam_map(public_state['beams'])
    if beam_id not in b_map:
        return False
    half_span = int(b_map[beam_id]['half_span'])
    max_mov = sum(int(w['mass']) * half_span for w in public_state['movable_weights'] if w['beam'] == beam_id)
    eff_fixed = _effective_fixed_torque(
        beam_id, public_state['beams'], public_state['fixed_weights'], public_state['movable_weights']
    )
    return abs(eff_fixed) > max_mov