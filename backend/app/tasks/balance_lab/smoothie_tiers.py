"""Difficulty profiles and exact certificate checks for smoothie puzzles."""

from fractions import Fraction
from functools import lru_cache
from itertools import product
from math import gcd

from .common import SMOOTHIE_MIX, operation
from .coupled import FRUITS, RANGES, graph, move


def dot(weights, node):
    return sum(a * b for a, b in zip(weights, node, strict=True))


def primitive(mix):
    divisor = gcd(*mix)
    return tuple(value // divisor for value in mix)


@lru_cache
def vectors(weights, modulus, reaction, expensive):
    span = range(-3, 4) if reaction else range(5)
    result = []
    for delta in product(span, repeat=3):
        gains = sum(max(value, 0) for value in delta)
        losses = sum(max(-value, 0) for value in delta)
        if reaction:
            valid = 1 <= gains <= 4 and (2 if expensive else 1) <= losses <= 3
        else:
            valid = 2 <= gains <= 4
        if valid and dot(weights, delta) % modulus == 0:
            result.append(delta)
    return tuple(result)


def profile(rng, tier):
    modulus = (1, 3, 5, 7, 7)[tier - 1]
    weights = list((1, 1, 1) if tier == 1 else (1, 1, 2) if tier == 2 else
                   rng.choice(((1, 2, 3), (1, 2, 4))) if tier == 3 else (1, 2, 4))
    if tier < 4:
        rng.shuffle(weights)
    else:
        offset = rng.randrange(3)
        weights = weights[offset:] + weights[:offset]
    weights = tuple(weights)
    types = (
        ('pour', 'pour', 'pour'), ('pour', 'pour', 'react'),
        ('pour', 'pour', 'react', 'react'), ('pour', 'pour', 'react', 'cyclic_shift'),
        ('pour', 'react', 'cyclic_shift', 'double'),
    )[tier - 1]
    ops = []
    used = set()
    for index, op_type in enumerate(types):
        spec = {'type': op_type}
        if op_type == 'cyclic_shift':
            label = 'Сдвиг вкусов по кругу: клубника → банан → манго → клубника'
        elif op_type == 'double':
            label = 'Удвоить содержимое стакана ×2'
        else:
            choices = vectors(weights, modulus, op_type == 'react', tier == 5)
            delta = rng.choice([item for item in choices if item not in used])
            used.add(delta)
            spec['delta'] = list(delta)
            label = ', '.join(f'{value:+d} {fruit}' for fruit, value in zip(FRUITS, delta, strict=True) if value)
        ops.append(operation(index, label, spec))
    return {'tier': tier, 'max_portions': 40, 'fruits': FRUITS, 'ops': ops}, weights, modulus


def distance(node, mix):
    """L1 error as an integer numerator over the current volume."""
    total = sum(node)
    return sum(abs(100 * value - percent * total) for value, percent in zip(node, mix, strict=True))


def greedy_fails(start, config, mix):
    @lru_cache(maxsize=None)
    def succeeds(node):
        error = Fraction(distance(node, mix), sum(node))
        if error == 0:
            return True
        candidates = []
        for op in config['ops']:
            nxt = move(SMOOTHIE_MIX, node, op['spec'], config)
            if nxt is not None:
                next_error = Fraction(distance(nxt, mix), sum(nxt))
                if next_error < error:
                    candidates.append((next_error, nxt))
        if not candidates:
            return False
        best = min(score for score, _ in candidates)
        return any(succeeds(nxt) for score, nxt in candidates if score == best)

    return not succeeds(start)



@lru_cache
def zero_targets(weights, modulus):
    return [(a, b, 100 - a - b) for a in range(5, 91, 5) for b in range(5, 96 - a, 5)
            if (100 - a - b) >= 5 and dot(weights, primitive((a, b, 100 - a - b))) % modulus == 0]


def unreachable_target(rng, config, weights, modulus, start, paths):
    tier = config['tier']
    if tier == 1:
        inputs = [start, *(op['spec']['delta'] for op in config['ops'])]
        separators = [
            w for w in product(range(-3, 4), repeat=3)
            if min(w) < 0 < max(w) and all(dot(w, node) <= 0 for node in inputs)
        ]
        targets = [mix for mix in zero_targets(weights, 1) if all(
            any(100 * node[i] < mix[i] * sum(node) for node in inputs) and
            any(100 * node[i] > mix[i] * sum(node) for node in inputs) for i in range(3))]
        rng.shuffle(targets)
        for mix in targets:
            separator = next((w for w in separators if dot(w, mix) > 0), None)
            if separator is not None:
                return mix, {'kind': 'convex_cone_separator', 'weights': list(separator)}
        return None
    if dot(weights, start) % modulus == 0:
        return None
    targets = list(zero_targets(weights, modulus))
    rng.shuffle(targets)
    for mix in targets:
        if not all(any(100 * node[i] < mix[i] * sum(node) for node in paths) and
                   any(100 * node[i] > mix[i] * sum(node) for node in paths) for i in range(3)):
            continue
        if not any(distance(node, mix) <= 18 * sum(node) for node in paths):
            continue
        certificate = {'kind': 'modular_zero_invariant', 'weights': list(weights), 'modulus': modulus}
        if tier >= 4:
            certificate.update(kind='multiplicative_zero_invariant', multipliers=[2])
        return mix, certificate
    return None


def smoothie_candidate(rng, difficulty, reachable):
    config, weights, modulus = profile(rng, difficulty)
    start = rng.choice([(a, b, c) for a, b, c in product(range(1, 5), repeat=3) if 3 <= a + b + c <= 6])
    paths = graph(SMOOTHIE_MIX, start, config)
    if not reachable:
        result = unreachable_target(rng, config, weights, modulus, start, paths)
        if result:
            mix, certificate = result
            return config, start, {'mix': list(mix)}, None, certificate
        return None
    lower, upper = RANGES[SMOOTHIE_MIX][difficulty - 1]
    first = {}
    for node, path in paths.items():
        total = sum(node)
        if all(100 * value % total == 0 for value in node):
            first.setdefault(tuple(100 * value // total for value in node), (node, path))
    candidates = [(mix, node, path) for mix, (node, path) in first.items() if lower <= len(path) <= upper]
    rng.shuffle(candidates)
    required = {2: 'react', 4: 'cyclic_shift', 5: 'double'}.get(difficulty)
    blocked = tuple(op['id'] for op in config['ops'] if op['spec']['type'] == required)
    reduced = graph(SMOOTHIE_MIX, start, config, blocked=blocked) if blocked and candidates else {}
    for mix, node, path in candidates:
        if difficulty == 3:
            base = primitive(mix)
            residue = dot(weights, base) % modulus
            if residue in (0, dot(weights, start) % modulus) or sum(node) // sum(base) not in (2, 3, 4):
                continue
        if any(len(route) <= len(path) and not distance(other, mix) for other, route in reduced.items()):
            continue
        if difficulty >= 3 and not greedy_fails(start, config, mix):
            continue
        return config, start, {'mix': list(mix)}, list(path), None
    return None


def check_certificate(certificate, start, target, config):
    weights = certificate.get('weights', ())
    if len(weights) != 3 or any(type(weight) is not int for weight in weights):
        return False
    base = primitive(target['mix'])
    ops = config['ops']
    tier = config['tier']
    kind = certificate.get('kind')
    if tier == 1:
        return (kind == 'convex_cone_separator' and min(weights) < 0 < max(weights)
                and dot(weights, start) <= 0 and dot(weights, base) > 0
                and all(op['spec']['type'] == 'pour' and dot(weights, op['spec']['delta']) <= 0 for op in ops))
    modulus = (1, 3, 5, 7, 7)[tier - 1]
    residues = tuple(weight % modulus for weight in weights)
    if (certificate.get('modulus') != modulus or 0 in residues or len(set(residues)) == 1
            or dot(weights, start) % modulus == 0 or dot(weights, base) % modulus != 0):
        return False
    if tier < 4 and kind != 'modular_zero_invariant':
        return False
    if tier >= 4 and (kind != 'multiplicative_zero_invariant' or certificate.get('multipliers') != [2]):
        return False
    for op in ops:
        spec = op['spec']
        if spec['type'] in ('pour', 'react'):
            if dot(weights, spec['delta']) % modulus:
                return False
        elif spec['type'] == 'cyclic_shift' and tier >= 4:
            if tuple((2 * weight) % modulus for weight in weights) != (*residues[1:], residues[0]):
                return False
        elif spec['type'] != 'double' or tier != 5:
            return False
    return True
