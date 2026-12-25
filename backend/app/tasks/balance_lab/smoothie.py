"""smoothie_mix: blend exact fruit percentages by pouring scoops from pitchers."""

from __future__ import annotations

import math
import random
from fractions import Fraction

from app.task_support.family import State

from .common import (
    MAX_GENERATION_ATTEMPTS,
    SMOOTHIE_MIX,
    STEPS_SOFT_CAP,
    Operation,
    balance_task,
    checked_difficulty,
    is_reachable_seed,
    operation,
    seeded_rng,
)

FRUITS_2 = ('Клубника', 'Банан')
FRUITS_3 = ('Клубника', 'Банан', 'Манго')
MAX_PORTIONS = STEPS_SOFT_CAP

PROMPT_2 = (
    'На столе стоят два кувшина со смузи. Добавляйте по одной порции из кувшинов в стакан, '
    'чтобы получить точный рецепт клиента, или докажите, что заказ выполнить невозможно.'
)
PROMPT_3 = (
    'На столе стоят три кувшина со смузи. Добавляйте по одной порции из кувшинов в стакан, '
    'чтобы получить точный рецепт клиента, или докажите, что заказ выполнить невозможно.'
)

# Все шаблоны имеют c3 == 1 и gcd(c1, c2, c3) == 1; перед выдачей кувшины перемешиваются.
COUNT_TEMPLATES_3: dict[int, tuple[tuple[int, int, int], ...]] = {
    2: ((1, 1, 1), (2, 1, 1)),
    3: ((2, 1, 1), (3, 1, 1), (2, 2, 1)),
    4: ((3, 1, 1), (2, 2, 1), (4, 1, 1), (3, 2, 1)),
    5: ((3, 2, 1), (4, 2, 1), (3, 3, 1), (5, 2, 1), (4, 3, 1)),
}

COUNT_TEMPLATES_2: tuple[tuple[int, int], ...] = (
    (1, 1),
    (1, 2),
    (2, 1),
    (1, 3),
    (3, 1),
)

_TRIPLE_POOL: tuple[tuple[int, int, int], ...] = tuple(
    (x, y, 100 - x - y)
    for x in range(5, 90, 5)
    for y in range(5, 95 - x, 5)
    if 5 <= 100 - x - y <= 85
)


def _dot(a: list[int] | tuple[int, ...], b: list[int] | tuple[int, ...]) -> int:
    return sum(int(x) * int(y) for x, y in zip(a, b, strict=True))


def _cross3(a: tuple[int, int, int] | list[int], b: tuple[int, int, int] | list[int]) -> tuple[int, int, int]:
    return (
        int(a[1]) * int(b[2]) - int(a[2]) * int(b[1]),
        int(a[2]) * int(b[0]) - int(a[0]) * int(b[2]),
        int(a[0]) * int(b[1]) - int(a[1]) * int(b[0]),
    )


def _det3(
    v0: tuple[int, int, int] | list[int],
    v1: tuple[int, int, int] | list[int],
    v2: tuple[int, int, int] | list[int],
) -> int:
    return _dot(v0, _cross3(v1, v2))


def _barycentric_coords(pitcher_mixes: list[list[int]], target_mix: list[int]) -> list[Fraction] | None:
    if len(pitcher_mixes) == 2:
        a, b = int(pitcher_mixes[0][0]), int(pitcher_mixes[1][0])
        if a == b:
            return None
        l0 = Fraction(int(target_mix[0]) - b, a - b)
        l1 = Fraction(1) - l0
        return [l0, l1]
    if len(pitcher_mixes) == 3:
        v0, v1, v2 = pitcher_mixes
        det = _det3(v0, v1, v2)
        if det == 0:
            return None
        l0 = Fraction(_dot(target_mix, _cross3(v1, v2)), det)
        l1 = Fraction(_dot(v0, _cross3(target_mix, v2)), det)
        l2 = Fraction(_dot(v0, _cross3(v1, target_mix)), det)
        return [l0, l1, l2]
    return None


def _reduce_vector(vec: tuple[int, ...]) -> list[int]:
    divisor = 0
    for value in vec:
        divisor = math.gcd(divisor, abs(value))
    return [value // divisor for value in vec] if divisor > 1 else list(vec)


def _separating_certificate(pitcher_mixes: list[list[int]], target_mix: list[int], lambdas: list[Fraction]) -> State:
    if len(pitcher_mixes) == 2:
        lo = min(pitcher_mixes[0][0], pitcher_mixes[1][0])
        hi = max(pitcher_mixes[0][0], pitcher_mixes[1][0])
        if target_mix[0] > hi:
            weights = [1, 0]
        elif target_mix[0] < lo:
            weights = [-1, 0]
        else:
            raise RuntimeError('Target inside 2-pitcher segment cannot be unreachable')
        return {
            'kind': 'separating_hyperplane',
            'weights': weights,
            'max_pitcher_dot': max(_dot(weights, mix) for mix in pitcher_mixes),
            'target_dot': _dot(weights, target_mix),
        }

    neg_index = min(range(3), key=lambda idx: lambdas[idx])
    other = [idx for idx in range(3) if idx != neg_index]
    normal = _cross3(pitcher_mixes[other[0]], pitcher_mixes[other[1]])
    if _dot(normal, pitcher_mixes[neg_index]) > 0:
        normal = (-normal[0], -normal[1], -normal[2])
    weights = _reduce_vector(normal)
    max_dot = max(_dot(weights, mix) for mix in pitcher_mixes)
    target_dot = _dot(weights, target_mix)
    if target_dot <= max_dot:
        raise RuntimeError('Separating hyperplane failed to separate unreachable target')
    return {
        'kind': 'separating_hyperplane',
        'weights': weights,
        'max_pitcher_dot': max_dot,
        'target_dot': target_dot,
    }


def _pitcher_ops(pitchers: list[State], fruits: tuple[str, ...]) -> list[Operation]:
    ops: list[Operation] = []
    for index, pitcher in enumerate(pitchers):
        parts = ', '.join(
            f'{pct}% {fruit.lower()}'
            for fruit, pct in zip(fruits, pitcher['mix'], strict=True)
            if pct > 0
        )
        ops.append(
            operation(
                index,
                f'+1 порция · Кувшин {index + 1} ({parts})',
                {'kind': 'pour', 'pitcher_index': index},
            )
        )
    return ops


def _generate_two_pitchers(rng: random.Random, reachable: bool) -> tuple[list[list[int]], list[int], list[str] | None, State | None]:
    c1, c2 = rng.choice(COUNT_TEMPLATES_2)
    total = c1 + c2
    pairs = [
        (a, b)
        for a in range(15, 90, 5)
        for b in range(15, 90, 5)
        if 20 <= abs(a - b) <= 60 and (c1 * a + c2 * b) % total == 0
    ]
    a, b = rng.choice(pairs)
    mixes = [[a, 100 - a], [b, 100 - b]]
    if reachable:
        t0 = (c1 * a + c2 * b) // total
        target_mix = [t0, 100 - t0]
        witness = ['op1'] * c1 + ['op2'] * c2
        return mixes, target_mix, witness, None

    lo, hi = min(a, b), max(a, b)
    outside = [x for x in range(5, 100, 5) if x < lo or x > hi]
    t0 = rng.choice(outside)
    target_mix = [t0, 100 - t0]
    lambdas = _barycentric_coords(mixes, target_mix)
    assert lambdas is not None
    return mixes, target_mix, None, _separating_certificate(mixes, target_mix, lambdas)


def _generate_three_pitchers(
    rng: random.Random, difficulty: int, reachable: bool
) -> tuple[list[list[int]], list[int], list[str] | None, State | None]:
    if reachable:
        c0, c1, c2 = rng.choice(COUNT_TEMPLATES_3[difficulty])
        total = c0 + c1 + c2
        for _ in range(MAX_GENERATION_ATTEMPTS):
            v0, v1 = rng.sample(_TRIPLE_POOL, 2)
            r0 = (-(c0 * v0[0] + c1 * v1[0])) % total
            r1 = (-(c0 * v0[1] + c1 * v1[1])) % total
            candidates = [
                v2
                for v2 in _TRIPLE_POOL
                if v2[0] % total == r0
                and v2[1] % total == r1
                and abs(_det3(v0, v1, v2)) >= 4000
            ]
            if not candidates:
                continue
            v2 = rng.choice(candidates)
            target_mix = [
                (c0 * v0[i] + c1 * v1[i] + c2 * v2[i]) // total
                for i in range(3)
            ]
            items = [(list(v0), c0), (list(v1), c1), (list(v2), c2)]
            rng.shuffle(items)
            mixes = [item[0] for item in items]
            counts = [item[1] for item in items]
            witness = [
                f'op{idx + 1}'
                for idx, count in enumerate(counts)
                for _ in range(count)
            ]
            return mixes, target_mix, witness, None
        raise RuntimeError('Unable to generate reachable 3-pitcher smoothie task')

    for _ in range(MAX_GENERATION_ATTEMPTS):
        v0, v1, v2 = rng.sample(_TRIPLE_POOL, 3)
        if abs(_det3(v0, v1, v2)) < 4000:
            continue
        mixes = [list(v0), list(v1), list(v2)]
        mins = [min(mix[i] for mix in mixes) for i in range(3)]
        maxs = [max(mix[i] for mix in mixes) for i in range(3)]
        outside_box: list[tuple[list[int], list[Fraction]]] = []
        tricky_strict: list[tuple[list[int], list[Fraction]]] = []
        tricky_loose: list[tuple[list[int], list[Fraction]]] = []

        for triple in _TRIPLE_POOL:
            t_list = list(triple)
            lambdas = _barycentric_coords(mixes, t_list)
            if lambdas is None or min(lambdas) >= 0:
                continue
            in_loose = all(mins[i] <= t_list[i] <= maxs[i] for i in range(3))
            in_strict = all(mins[i] < t_list[i] < maxs[i] for i in range(3))
            if in_strict:
                tricky_strict.append((t_list, lambdas))
            elif in_loose:
                tricky_loose.append((t_list, lambdas))
            else:
                outside_box.append((t_list, lambdas))

        if difficulty >= 3:
            chosen_pool = tricky_strict or tricky_loose
        else:
            chosen_pool = outside_box or tricky_loose
        if not chosen_pool:
            continue
        target_mix, lambdas = rng.choice(chosen_pool)
        cert = _separating_certificate(mixes, target_mix, lambdas)
        return mixes, target_mix, None, cert

    raise RuntimeError('Unable to generate unreachable 3-pitcher smoothie task')


def generate_smoothie_mix_task(*, seed: int, difficulty: int) -> tuple[State, State]:
    difficulty = checked_difficulty(difficulty)
    rng = seeded_rng(seed, SMOOTHIE_MIX)
    reachable = is_reachable_seed(seed, SMOOTHIE_MIX)

    if difficulty == 1:
        fruits = FRUITS_2
        prompt = PROMPT_2
        mixes, target_mix, witness, certificate = _generate_two_pitchers(rng, reachable)
    else:
        fruits = FRUITS_3
        prompt = PROMPT_3
        mixes, target_mix, witness, certificate = _generate_three_pitchers(rng, difficulty, reachable)

    pitchers = [
        {'id': f'p{index + 1}', 'label': f'Кувшин {index + 1}', 'mix': mix}
        for index, mix in enumerate(mixes)
    ]
    start = {'portions': [0] * len(pitchers)}
    target = {'mix': target_mix}
    ops = _pitcher_ops(pitchers, fruits)

    return balance_task(
        sub_kind=SMOOTHIE_MIX,
        prompt=prompt,
        difficulty=difficulty,
        ops=ops,
        start=start,
        target=target,
        witness=witness,
        certificate=certificate,
        extra_public={
            'fruits': list(fruits),
            'pitchers': pitchers,
            'current_mix': None,
            'max_portions': MAX_PORTIONS,
        },
        extra_private={
            'pitchers': pitchers,
            'max_portions': MAX_PORTIONS,
        },
    )


def apply_pour(state: State, spec: State, public_state: State) -> State | None:
    portions = [int(value) for value in state['portions']]
    max_portions = int(public_state.get('max_portions', MAX_PORTIONS))
    if sum(portions) >= max_portions:
        return None
    index = int(spec['pitcher_index'])
    if not 0 <= index < len(portions):
        return None
    portions[index] += 1
    return {'portions': portions}


def current_mix_percentages(state: State, public_state: State) -> list[float] | None:
    portions = [int(value) for value in state['portions']]
    total = sum(portions)
    if total <= 0:
        return None
    pitchers = public_state['pitchers']
    fruit_count = len(pitchers[0]['mix'])
    return [
        round(
            sum(portions[p_idx] * int(pitchers[p_idx]['mix'][f_idx]) for p_idx in range(len(pitchers)))
            / total,
            1,
        )
        for f_idx in range(fruit_count)
    ]


def is_smoothie_balanced(state: State, target: State, container: State) -> bool:
    """Exact integer cross-multiplication check (no floating-point drift)."""

    portions = [int(value) for value in state['portions']]
    total = sum(portions)
    if total <= 0:
        return False
    pitchers = container['pitchers']
    target_mix = [int(value) for value in target['mix']]
    return all(
        sum(portions[p_idx] * int(pitchers[p_idx]['mix'][f_idx]) for p_idx in range(len(pitchers)))
        == target_mix[f_idx] * total
        for f_idx in range(len(target_mix))
    )


def shortest_smoothie_witness(public_state: State) -> list[str] | None:
    mixes = [[int(v) for v in p['mix']] for p in public_state['pitchers']]
    target_mix = [int(v) for v in public_state['target']['mix']]
    lambdas = _barycentric_coords(mixes, target_mix)
    if lambdas is None or any(weight < 0 for weight in lambdas):
        return None
    denom = 1
    for weight in lambdas:
        denom = math.lcm(denom, weight.denominator)
    counts = [int(weight * denom) for weight in lambdas]
    total = sum(counts)
    if total <= 0 or total > int(public_state.get('max_portions', MAX_PORTIONS)):
        return None
    return [f'op{idx + 1}' for idx, count in enumerate(counts) for _ in range(count)]


def hyperplane_separates(certificate: State, _start: State, target: State, public_state: State) -> bool:
    weights = [int(value) for value in certificate.get('weights', [])]
    pitchers = public_state['pitchers']
    target_mix = [int(value) for value in target['mix']]
    if len(weights) != len(target_mix):
        return False
    max_pitcher_dot = max(_dot(weights, p['mix']) for p in pitchers)
    return _dot(weights, target_mix) > max_pitcher_dot