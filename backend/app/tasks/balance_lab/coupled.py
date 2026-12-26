"""Finite state generators for coupled pours and two-beam mobiles."""

from collections import deque
from fractions import Fraction
from itertools import product

from .common import MOBILE_BALANCE, SMOOTHIE_MIX, STEPS_SOFT_CAP, balance_task, checked_difficulty, is_reachable_seed, operation, seeded_rng

MODEL = 'coupled'
FRUITS = ['Клубника', 'Банан', 'Манго']
RANGES = {
    SMOOTHIE_MIX: ((3, 4), (4, 5), (5, 7), (6, 9), (7, 11)),
    MOBILE_BALANCE: ((3, 4), (4, 5), (5, 7), (6, 9), (8, 12)),
}


def key(kind, state):
    if kind == SMOOTHIE_MIX:
        return tuple(state['units'])
    return (*state['positions'], state['flipped'], state['swapped'])


def state_for(kind, node):
    if kind == SMOOTHIE_MIX:
        return {'units': list(node)}
    a, b, flipped, swapped = node
    return {'positions': [a, b], 'flipped': flipped, 'swapped': swapped}


def move(kind, node, spec, config):
    if kind == SMOOTHIE_MIX:
        op_type = spec.get('type')
        if op_type == 'cyclic_shift':
            return node[2], node[0], node[1]
        if op_type == 'double':
            return tuple(2 * value for value in node) if 2 * sum(node) <= config['max_portions'] else None
        result = tuple(a + b for a, b in zip(node, spec['delta'], strict=True))
        return result if min(result) >= 0 and 0 < sum(result) <= config['max_portions'] else None
    a, b, flipped, swapped = node
    action = spec['action']
    if action == 'flip':
        return a, -b, not flipped, swapped
    if action == 'swap':
        return a, b, flipped, not swapped
    a, b = a + spec['shift'], b + spec['shift']
    return (a, b, flipped, swapped) if abs(a) <= 4 and abs(b) <= 3 else None


def unavailable(kind, node, config):
    return [op['id'] for op in config['ops'] if move(kind, node, op['spec'], config) is None]



def effective_weights(state, config):
    fixed = [dict(w, pos=-w['pos']) if state['flipped'] and w['beam'] == 'b1' else w
             for w in config['fixed_weights']]
    top, bottom = config['movable_weights']
    movable = [dict(top, mass=bottom['mass']), dict(bottom, mass=top['mass'])] if state['swapped'] else [top, bottom]
    return fixed, movable


def torque(node, config):
    a, b, flipped, swapped = node
    top, bottom = config['fixed_weights']
    mass_a, mass_b = (w['mass'] for w in config['movable_weights'])
    if swapped:
        mass_a, mass_b = mass_b, mass_a
    hook = config['beams'][1]['hook_pos']
    return (top['mass'] * top['pos'] + mass_a * a + hook * (bottom['mass'] + mass_b),
            bottom['mass'] * bottom['pos'] * (-1 if flipped else 1) + mass_b * b)


def ratio(node):
    return tuple(Fraction(value, sum(node)) for value in node)


def percentages(node):
    return [float(round(value * 100, 2)) for value in ratio(node)]


def goal(kind, node, target, config):
    if kind != SMOOTHIE_MIX:
        return torque(node, config) == (0, 0)
    if 'ratio' in target and config.get('tier') is None:
        return ratio(node) == ratio(target['ratio'])
    return all(value * 100 == percent * sum(node) for value, percent in zip(node, target['mix'], strict=True))


def graph(kind, start, config, *, blocked=(), error=None):
    paths = {start: ()}
    queue = deque([start])
    while queue:
        node = queue.popleft()
        path = paths[node]
        if len(path) == STEPS_SOFT_CAP:
            continue
        for op in config['ops']:
            if op['id'] in blocked:
                continue
            nxt = move(kind, node, op['spec'], config)
            if nxt is None or nxt in paths or (error is not None and error(nxt) > error(node)):
                continue
            paths[nxt] = (*path, op['id'])
            queue.append(nxt)
    return paths


def shortest(kind, start, target, config):
    return next((list(path) for node, path in graph(kind, start, config).items()
                 if goal(kind, node, target, config)), None)


def mobile_config(rng):
    beams = [
        {'id': 'b0', 'label': 'Верхняя', 'half_span': 4},
        {'id': 'b1', 'label': 'Нижняя', 'half_span': 3, 'parent_beam': 'b0', 'hook_pos': rng.choice((-2, -1, 1, 2))},
    ]
    fixed = [{'beam': beam, 'pos': rng.choice((-3, -2, -1, 1, 2, 3)), 'mass': rng.randrange(1, 6)}
             for beam in ('b0', 'b1')]
    masses = rng.sample(range(1, 6), 2)
    movable = [{'id': name, 'label': name, 'beam': beam, 'mass': mass}
               for name, beam, mass in zip(('A', 'B'), ('b0', 'b1'), masses, strict=True)]
    ops = [
        operation(0, 'Сдвинуть оба крючка вправо', {'action': 'shift', 'shift': 1}),
        operation(1, 'Сдвинуть оба крючка влево', {'action': 'shift', 'shift': -1}),
        operation(2, 'Перевернуть нижнюю перекладину', {'action': 'flip'}),
        operation(3, 'Обменять грузы A и B', {'action': 'swap'}),
    ]
    return {'beams': beams, 'fixed_weights': fixed, 'movable_weights': movable, 'ops': ops}


def parity_obstacle(start, config):
    parity = (start[0] - start[1]) % 2
    candidates = product(range(-4, 5), range(-3, 4), (False, True), (False, True))
    solutions = [node for node in candidates if torque(node, config) == (0, 0)]
    return bool(solutions) and all((node[0] - node[1]) % 2 != parity for node in solutions)


def division_obstacle(config):
    top, bottom = config['fixed_weights']
    hook = config['beams'][1]['hook_pos']
    masses = [weight['mass'] for weight in config['movable_weights']]
    return (all((top['mass'] * top['pos'] + hook * (bottom['mass'] + mass_b)) % mass_a
                for mass_a, mass_b in (masses, masses[::-1]))
            or all(bottom['mass'] * bottom['pos'] % mass for mass in masses))



def avoids_edge(start, config, max_steps, max_flips):
    queue = deque([(start, 0, 0)])
    visited = {(start, 0)}
    while queue:
        node, steps, flips = queue.popleft()
        if torque(node, config) == (0, 0):
            return True
        if steps == max_steps or abs(node[0]) == 4 or abs(node[1]) == 3:
            continue
        for op in config['ops']:
            nxt = move(MOBILE_BALANCE, node, op['spec'], config)
            flip_count = flips + (op['id'] == 'op3') if max_flips is not None else 0
            if nxt is None or (max_flips is not None and flip_count > max_flips):
                continue
            if (nxt, flip_count) not in visited:
                visited.add((nxt, flip_count))
                queue.append((nxt, steps + 1, flip_count))
    return False



def mobile_candidate(rng, difficulty, reachable):
    config = mobile_config(rng)
    lower, upper = RANGES[MOBILE_BALANCE][difficulty - 1]
    target = {'balanced': True}
    balanced = [node for node in product(range(-4, 5), range(-3, 4), (False, True), (False, True))
                if torque(node, config) == (0, 0)]
    if not balanced:
        if not reachable and difficulty == 1:
            start = (rng.randrange(-4, 5), rng.randrange(-3, 4), False, False)
            if division_obstacle(config):
                return config, start, target, None, {'kind': 'mobile_divisibility'}
        return None
    parities = {(node[0] - node[1]) % 2 for node in balanced}
    starts = [(a, b, False, False) for a, b in product(range(-4, 5), range(-3, 4))]
    rng.shuffle(starts)
    for start in starts:
        if ((start[0] - start[1]) % 2 in parities) != reachable:
            continue
        paths = graph(MOBILE_BALANCE, start, config)
        values = {node: torque(node, config) for node in paths}
        path = next((route for node, route in paths.items() if values[node] == (0, 0)), None)
        if not reachable:
            if difficulty != 1 and path is None and all(any(value[i] == 0 for value in values.values()) for i in (0, 1)):
                return config, start, target, None, {'kind': 'hook_parity'}
            continue
        if path is None or not lower <= len(path) <= upper:
            continue
        special = sum(label in ('op3', 'op4') for label in path)
        if (difficulty == 1 and special != 1) or (difficulty == 2 and not special):
            continue
        node = start
        route_nodes = [start]
        for label in path:
            node = move(MOBILE_BALANCE, node, config['ops'][int(label[-1]) - 1]['spec'], config)
            route_nodes.append(node)
        edge = any(abs(a) == 4 or abs(b) == 3 for a, b, _, _ in route_nodes[:-1])
        if difficulty == 3 and not any(0 in values[node] for node in route_nodes[:-1]):
            continue
        if difficulty == 4 and (path.count('op3') < 2 and not edge or avoids_edge(start, config, len(path), 1)):
            continue
        if difficulty == 5 and (not edge or avoids_edge(start, config, len(path), None)):
            continue
        if difficulty >= 3:
            if not {'op3', 'op4'} <= set(path):
                continue
            def error(node):
                return sum(map(abs, values[node]))
            monotone = graph(MOBILE_BALANCE, start, config, error=error)
            if any(values[node] == (0, 0) and len(route) == len(path) for node, route in monotone.items()):
                continue
            if any(any(values[node] == (0, 0) and len(route) <= len(path) for node, route in
                       graph(MOBILE_BALANCE, start, config, blocked=(op_id,)).items())
                   for op_id in ('op3', 'op4')):
                continue
        return config, start, target, list(path), None
    return None


def generate(kind, seed, difficulty):
    checked_difficulty(difficulty)
    rng = seeded_rng(seed, kind + ':coupled')
    reachable = is_reachable_seed(seed, kind)
    from .smoothie_tiers import smoothie_candidate

    candidate = smoothie_candidate if kind == SMOOTHIE_MIX else mobile_candidate
    for _ in range(2048):
        result = candidate(rng, difficulty, reachable)
        if result is not None:
            break
    else:
        raise RuntimeError(f'No coupled puzzle for {kind}, level {difficulty}, seed {seed}')
    config, node, target, witness, certificate = result
    initial = state_for(kind, node)
    config = dict(config, model=MODEL, difficulty=difficulty)
    if kind == SMOOTHIE_MIX:
        extra = {'current_mix': percentages(node)}
        prompt = ('Приготовьте точный рецепт. Кнопки добавляют порции или превращают одни ингредиенты '
                  'в другие. Если нужных порций нет, реакция недоступна. Проценты на экране округлены. '
                  'Если рецепт недостижим, ответьте impossible.')
    else:
        fixed, movable = effective_weights(initial, config)
        extra = {'torques': list(torque(node, config)), 'fixed_weights': fixed, 'movable_weights': movable}
        prompt = ('Уравновесьте обе перекладины. Крючки сдвигаются вместе, нижняя перекладина '
                  'переворачивается, а при обмене меняются массы грузов на крючках.')
    extra['unavailable_ops'] = unavailable(kind, node, config)
    exported = {} if kind == SMOOTHIE_MIX else initial
    ops = config['ops']
    public, private = balance_task(
        sub_kind=kind, difficulty=difficulty, prompt=prompt, ops=ops, start=initial, target=target,
        witness=witness, certificate=certificate, extra_public={**config, **extra, 'start': exported, 'current': exported},
        extra_private=config,
    )
    return public, private
