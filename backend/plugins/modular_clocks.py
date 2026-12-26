"""Многослойные модульные часы для SiriusGate Toolkit."""

from collections import deque
from itertools import product
from math import cos, sin, tau

from sirius_gate_toolkit import (
    AnswerCheckResult,
    EllipsePrimitive,
    GeneratedVariant,
    LinePrimitive,
    PaletteItem,
    PluginActionResult,
    PluginMeta,
    PointPrimitive,
    PolygonPrimitive,
    SceneBounds,
    SceneCounter,
    SceneDescriptor,
    TaskPlugin,
    TextPrimitive,
    VariantValidation,
)

TITLE = 'Многослойные модульные часы'
PRESS_LIMIT = 25
BUDGET = (
    f'За попытку доступно {PRESS_LIMIT} нажатий. Одно нажатие любой команды тратит один ход '
    'из общего счётчика. Отмена возвращает стрелки, но не восстанавливает нажатие. '
    'Сброс возвращает стрелки на старт. Счётчик потраченных нажатий не обнуляется. '
)
PROMPT = (
    'Поставьте все стрелки на заданное значение. Циферблаты связаны общим управлением: '
    'при нажатии одной кнопки та же команда применяется ко всем текущим показаниям. '
    'У каждой шкалы свой модуль, поэтому результаты могут различаться. '
    'Например, при +1 стрелка на 7 переходит на 8, а если 7 — последняя отметка шкалы, '
    'стрелка переходит на 1. Последняя отметка означает 0 по модулю этого циферблата. '
    'Вы можете обратиться к ассистенту. ' + BUDGET
)
GUIDE = 'Нажмите кнопку команды. Достигнув цели, отправьте результат.'
MOVES = (
    ('plus1', '+1', 1, 1, 'Прибавить 1'),
    ('minus2', '−2', 1, -2, 'Вычесть 2'),
    ('plus2', '+2', 1, 2, 'Прибавить 2'),
    ('minus3', '−3', 1, -3, 'Вычесть 3'),
    ('double', '×2', 2, 0, 'Удвоить показание'),
    ('reflect', 'Отразить', -1, 0, 'Вычесть показание из удвоенной цели'),
    ('doubleplus', '×2 + 1', 2, 1, 'Удвоить и прибавить 1'),
    ('tripleminus', '×3 − 1', 3, -1, 'Утроить и вычесть 1'),
)
LEVELS = (
    ((8, 12), (0, 1), 3, 4),
    ((10, 14, 15), (2, 3, 0), 6, 6),
    ((9, 15, 7), (2, 3, 4), 6, 7),
    ((9, 11, 13), (2, 3, 4, 5), 7, 8),
    ((6, 11, 13), (2, 3, 4), 7, 9),
)
LINKED = 'linked'
LINKED_TITLE = 'Связанные циферблаты'
LINKED_LEVELS = (
    ((13, 17, 19), (0, 3), (3,)),
    ((17, 19, 23), (0, 3), (4,)),
    ((23, 29, 31), (0, 3, 4), (4,)),
    ((43, 49, 55), (0, 3, 6), (5,)),
    ((55, 65, 77), (0, 3, 7), (5, 6)),
)
LEGACY_LINKED_MOVES = (MOVES[0], MOVES[3], MOVES[4])
LINKED_PROMPT = (
    'Поставьте все три стрелки на значение из поля «Общая цель». '
    'Кнопки команд меняют первый циферблат. Затем автоматически срабатывают две скрытые связи.\n\n'
    'Связь 1 → 2. Новое значение первого циферблата умножается на неизвестный множитель. '
    'Затем прибавляется неизвестная постоянная и берётся остаток по модулю второго циферблата.\n\n'
    'Связь 2 → 3. Уже обновлённое значение второго циферблата умножается на другой неизвестный множитель. '
    'Затем прибавляется своя неизвестная постоянная и берётся остаток по модулю третьего циферблата.\n\n'
    'Эти правила срабатывают при каждом нажатии. Последняя отметка означает 0 по модулю этого циферблата. '
    'Текущие значения и модули показаны над рисунком. Вы можете обратиться к ассистенту.\n\n'
    + BUDGET
    + 'Наблюдения сохраняются при сбросе.'
)
COLORS = ('#00695d', '#754719', '#47419a')


def _coefficients(move, target):
    _, _, a, b, _ = move
    return a, 2 * target if a == -1 else b


def _step(state, moduli, move, target):
    a, b = _coefficients(move, target)
    return tuple((a * x + b) % m for x, m in zip(state, moduli, strict=True))


def _search(moduli, moves, target, max_depth):
    goal = (target,) * len(moduli)
    predecessors = []
    for move in moves:
        a, b = _coefficients(move, target)
        by_clock = []
        for modulus in moduli:
            by_result = [[] for _ in range(modulus)]
            for x in range(modulus):
                by_result[(a * x + b) % modulus].append(x)
            by_clock.append(by_result)
        predecessors.append(by_clock)

    distance = {goal: 0}
    ways = {goal: 1}
    first = {}
    queue = deque([goal])
    while queue:
        state = queue.popleft()
        depth = distance[state] + 1
        if depth > max_depth:
            break
        for move, by_clock in zip(moves, predecessors, strict=True):
            for prev in product(*(by_result[x] for by_result, x in zip(by_clock, state, strict=True))):
                if prev not in distance:
                    distance[prev] = depth
                    ways[prev] = 0
                    first[prev] = move
                    queue.append(prev)
                if distance[prev] == depth:
                    ways[prev] = min(2, ways[prev] + ways[state])
    return distance, ways, first


def _route(start, moduli, target, first):
    route = []
    while start in first:
        move = first[start]
        route.append(move[0])
        start = _step(start, moduli, move, target)
    return route


def _start_ok(start, target):
    return target not in start and len(set(start)) == len(start)


def _route_ok(difficulty, route):
    return difficulty != 5 or (route.count('double') == 2 and 'plus2' in route and 'minus3' in route)


def _moves(public):
    if public['mode'] == LINKED:
        if public.get('linked_profile') == 'parity':
            return tuple(MOVES[i] for i in LINKED_LEVELS[public['difficulty'] - 1][1])
        if public.get('linked_profile'):
            return tuple(MOVES[i] for i in ((0, 3) if public['difficulty'] <= 2 else (0, 3, 4)))
        return LEGACY_LINKED_MOVES
    return tuple(MOVES[i] for i in LEVELS[public['difficulty'] - 1][1])


def _linked_position(x, rules, moduli, goal=0, bonuses=(0, 0)):
    a, b, c, d = rules
    _, second, third = moduli
    y = (a * x + b + bonuses[0] * ((x - goal) % 2)) % second
    return (x, y, (c * y + d + bonuses[1] * ((y - goal) % 2)) % third)


def _linked_prompt(difficulty):
    if difficulty < 4:
        return LINKED_PROMPT
    affected = 'В первой связи' if difficulty == 4 else 'В обеих связях'
    return (
        LINKED_PROMPT + f' {affected} есть дополнительный сдвиг: он срабатывает, если вход и цель '
        'разной чётности. Сравните отдельно ходы, где вход одинаковой чётности. Последняя отметка означает 0 по модулю этого циферблата.'
    )


def _advance(state, public, private, move):
    if public['mode'] == LINKED:
        (x,) = _step(state[:1], public['moduli'][:1], move, 0)
        return _linked_position(
            x, private['rules'], public['moduli'], public['target'], private.get('bonuses', (0, 0))
        )
    return _step(state, public['moduli'], move, public['target'])


def _is_goal(public, state):
    if public['mode'] == LINKED and not public.get('shared_goal'):
        return state[2] == public['target']
    return all(x == public['target'] for x in state)


def _shown(values, moduli):
    return [x or modulus for x, modulus in zip(values, moduli, strict=True)]


def _generate_linked(difficulty, rng):
    moduli, indices, depths = LINKED_LEVELS[difficulty - 1]
    first, second, third = moduli
    moves = tuple(MOVES[i] for i in indices)
    required_depth = rng.choice(depths)
    a, c = rng.randint(2, 4), rng.randint(2, 4)
    bonuses = (rng.randint(1, 2) if difficulty >= 4 else 0, rng.randint(1, 2) if difficulty == 5 else 0)
    goals = list(range(1, first))
    rng.shuffle(goals)
    for goal in goals:
        distance, ways, first_move = _search((first,), moves, goal, required_depth)
        candidates = [s for s, depth in distance.items() if depth == required_depth and ways[s] == 1]
        if candidates:
            start = rng.choice(candidates)
            route = _route(start, (first,), goal, first_move)
            rules = (a, (1 - a) * goal % second, c, (1 - c) * goal % third)
            initial = list(_linked_position(start[0], rules, moduli, goal, bonuses))
            variant = GeneratedVariant(
                _linked_prompt(difficulty),
                {
                    'mode': LINKED,
                    'difficulty': difficulty,
                    'moduli': list(moduli),
                    'linked_profile': 'parity',
                    'target': goal,
                    'shared_goal': True,
                    'start': initial,
                    'current': initial,
                    'sequence': [],
                    'observations': [],
                    'presses': 0,
                    'one_based': True,
                },
                {'rules': list(rules), 'bonuses': list(bonuses), 'route': route},
                'Нажмите кнопку команды. Когда достигнете цели, отправьте ответ.',
            )
            if _validate_linked(variant, difficulty).valid:
                return variant
    raise ValueError('Не найден вариант связанных циферблатов.')


def _validate_linked(variant, difficulty):
    public, private = variant.public_state, variant.private_state
    rules, bonuses = private['rules'], private['bonuses']
    moduli = tuple(public['moduli'])
    expected_moduli, _, depths = LINKED_LEVELS[difficulty - 1]
    m, n, p = expected_moduli
    a, b, c, d = rules
    start, target = public['start'], public['target']
    if (
        public['difficulty'] != difficulty
        or moduli != expected_moduli
        or not 0 <= target < p
        or not 0 <= start[0] < m
        or not (2 <= a <= 4 and 0 <= b < n and 2 <= c <= 4 and 0 <= d < p)
        or list(_linked_position(start[0], rules, moduli, target, bonuses)) != start
        or public['current'] != start
        or public['sequence']
        or public['observations']
        or public['presses']
    ):
        return VariantValidation(False, 'invalid_linked_start')
    goals = [x for x in range(m) if _is_goal(public, _linked_position(x, rules, moduli, target, bonuses))]
    if len(goals) != 1:
        return VariantValidation(False, 'invalid_linked_goal')
    distance, ways, first = _search((m,), _moves(public), goals[0], max(depths))
    origin = (start[0],)
    valid = (
        distance.get(origin, -1) in depths
        and ways.get(origin) == 1
        and private['route'] == _route(origin, (m,), goals[0], first)
    )
    if not valid:
        return VariantValidation(False, 'invalid_linked_route')
    final = tuple(_positions({**public, 'sequence': private['route']}, private))[-1]
    solved = _is_goal(public, final) and len(private['route']) <= PRESS_LIMIT
    return VariantValidation(solved, 'ok' if solved else 'unreachable_linked_goal')


def _positions(public, private):
    state = tuple(public['start'])
    yield state
    moves = {move[0]: move for move in _moves(public)}
    for item in public['sequence']:
        state = _advance(state, public, private, moves[item])
        yield state


def _clock(index, y, modulus, value, target, one_based):
    prefix = f'clock-{index}'
    x = 5.75
    color = COLORS[index]

    def position(j, radius):
        angle = tau * j / modulus
        dx = 4.1 * radius * sin(angle)
        return x + dx, y + 1.12 * radius * cos(angle) - 0.13 * dx

    items = [
        EllipsePrimitive(prefix + '-body', x, y - 0.29, 4.26, 1.16, -7, '#c7d2ca', '#607569', 0.07, False),
        EllipsePrimitive(prefix + '-face', x, y, 4.26, 1.16, -7, '#f5f7ea', '#607569', 0.065, False),
        EllipsePrimitive(prefix + '-inner', x, y, 3.18, 0.8, -7, '#e8eee1', '#bdcbbb', 0.04, False),
    ]
    for j in range(modulus):
        outer = position(j, 0.98)
        inner = position(j, 0.88)
        ink = '#9b3807' if j == target else '#52695c'
        items.append(LinePrimitive(f'{prefix}-tick-{j}', *inner, *outer, ink, 0.14 if j == target else 0.05))
        if modulus > 16 and j % 5 and j not in (value, target):
            continue
        items.append(
            TextPrimitive(
                f'{prefix}-number-{j}',
                *position(j, 0.75),
                str(modulus if one_based and j == 0 else j),
                0.31,
                ink,
                weight='bold' if j in (value, target) else 'normal',
            )
        )
    tip = position(value, 0.68)
    back = position(value + modulus / 2, 0.15)
    dx, dy = tip[0] - x, tip[1] - y
    length = (dx * dx + dy * dy) ** 0.5
    nx, ny = -0.16 * dy / length, 0.16 * dx / length
    items.extend(
        (
            PolygonPrimitive(
                prefix + '-hand', (tip, (x + nx, y + ny), back, (x - nx, y - ny)), color, color, 0.04
            ),
            PointPrimitive(prefix + '-hub', x, y, 0.18, '#faf4db', color, 0.07),
        )
    )
    return items


def _linked_mechanism(public):
    """Project the faces and front walls of three stacked cylinders onto the scene."""
    center = 5.6
    top = 9.8
    spacing = 3.65
    draw = []
    accents = ('#087768', '#9b4e14', '#5049a2')
    faces = ('#e1f3ed', '#fcf0dc', '#eeebfa')
    edges = ('#accfc2', '#e4c8a4', '#cbc3e8')
    for index in reversed(range(3)):
        modulus = public['moduli'][index]
        value = public['current'][index]
        target = public['target'] if public.get('shared_goal') or index == 2 else None
        y = top - spacing * index
        radius = 3.6
        depth = 0.19
        accent = accents[index]
        key = f'linked-ring-{index}'

        def project(angle, scale=1, drop=0, y=y, radius=radius):
            dx = radius * scale * sin(angle)
            return (center + dx, y + 0.34 * radius * scale * cos(angle) - 0.08 * dx - drop)

        rim = tuple(project(tau * i / 48) for i in range(48))
        front = tuple(project(tau * i / 48) for i in range(12, 37))
        lower = tuple((x, point_y - depth) for x, point_y in reversed(front))
        draw.extend(
            (
                PolygonPrimitive(
                    key + '-panel',
                    ((0.75, y - 1.53), (10.45, y - 1.53), (10.45, y + 1.53), (0.75, y + 1.53)),
                    '#ffffff',
                    '#dce4e4',
                    0.045,
                ),
                PolygonPrimitive(key + '-wall', front + lower, edges[index], accent, 0.045),
                PolygonPrimitive(key + '-face', rim, faces[index], accent, 0.055),
                PolygonPrimitive(
                    key + '-track',
                    tuple(project(tau * i / 48, 0.82) for i in range(48)),
                    '#f9fcfb',
                    edges[index],
                    0.045,
                ),
            )
        )
        for j in range(modulus):
            angle = tau * j / modulus
            is_target = j == target
            major = j % (10 if modulus > 40 else 5) == 0 or j == value or is_target
            ink = '#9b3807' if is_target else accent if j == value else '#50626c'
            draw.append(
                LinePrimitive(
                    f'{key}-tick-{j}',
                    *project(angle, 0.84 if major else 0.9),
                    *project(angle, 0.97),
                    ink,
                    0.12 if is_target else 0.075 if major else 0.035,
                )
            )
            if major:
                draw.append(
                    TextPrimitive(
                        f'{key}-number-{j}',
                        *project(angle, 0.72),
                        str(j or modulus),
                        0.32,
                        ink,
                        weight='bold' if j == value or is_target else 'normal',
                    )
                )
        angle = tau * value / modulus
        tip = project(angle, 0.64)
        back = project(angle + tau / 2, 0.14)
        dx, dy = tip[0] - center, tip[1] - y
        length = (dx * dx + dy * dy) ** 0.5
        nx, ny = -0.16 * dy / length, 0.16 * dx / length
        draw.extend(
            (
                PolygonPrimitive(
                    key + '-hand',
                    (tip, (center + nx, y + ny), back, (center - nx, y - ny)),
                    accent,
                    accent,
                    0.04,
                ),
                PointPrimitive(key + '-hub', center, y, 0.15, '#ffffff', accent, 0.06),
            )
        )
    return draw, SceneBounds(0.35, 10.85, 0.68, 11.62)


class ModularClocksPlugin(TaskPlugin):
    meta = PluginMeta(
        name='modular_clocks',
        title=TITLE,
        version='1.5.5',
        readable_versions=(
            '1.0.0',
            '1.0.1',
            '1.1.0',
            '1.2.0',
            '1.2.1',
            '1.2.2',
            '1.2.3',
            '1.2.4',
            '1.2.5',
            '1.2.6',
            '1.2.7',
            '1.2.8',
            '1.2.9',
            '1.3.0',
            '1.4.0',
            '1.5.0',
            '1.5.1',
            '1.5.2',
            '1.5.3',
            '1.5.4',
        ),
        author='Sirius Gate Hackathon',
        description='Синхронизируйте два или три циферблата общими командами.',
        variants=(('clocks', TITLE, PROMPT), (LINKED, LINKED_TITLE, LINKED_PROMPT)),
    )

    def generate_variant(self, difficulty, rng, context):
        modes = context.get('sub_kinds') or ('clocks',)
        if LINKED in modes and rng.choice(modes) == LINKED:
            return _generate_linked(difficulty, rng)
        moduli, indices, low, high = LEVELS[difficulty - 1]
        moves = tuple(MOVES[i] for i in indices)
        targets = list(range(1, min(moduli)))
        rng.shuffle(targets)
        for target in targets:
            distance, ways, first = _search(moduli, moves, target, high)
            candidates = []
            for state, depth in distance.items():
                if depth < low or ways[state] != 1 or not _start_ok(state, target):
                    continue
                route = _route(state, moduli, target, first)
                if _route_ok(difficulty, route):
                    candidates.append((state, route))
            if candidates:
                start, route = rng.choice(candidates)
                return GeneratedVariant(
                    PROMPT,
                    {
                        'mode': 'clocks',
                        'difficulty': difficulty,
                        'moduli': list(moduli),
                        'target': target,
                        'start': list(start),
                        'current': list(start),
                        'sequence': [],
                        'presses': 0,
                        'one_based': True,
                        'challenge_steps': len(route) if difficulty == 5 else None,
                    },
                    {'route': route},
                    GUIDE,
                )
        raise ValueError('Не найден допустимый вариант часов.')

    def validate_variant(self, variant, difficulty):
        public = variant.public_state
        if public['mode'] == LINKED:
            return _validate_linked(variant, difficulty)
        moduli, _, low, high = LEVELS[difficulty - 1]
        target, start = public['target'], tuple(public['start'])
        if (
            public['difficulty'] != difficulty
            or tuple(public['moduli']) != moduli
            or not 0 <= target < min(moduli)
            or len(start) != len(moduli)
            or not all(0 <= x < m for x, m in zip(start, moduli, strict=True))
            or not _start_ok(start, target)
            or public['current'] != list(start)
            or public['sequence']
            or public['presses'] != 0
        ):
            return VariantValidation(False, 'invalid_start')
        distance, ways, first = _search(moduli, _moves(public), target, high)
        route = _route(start, moduli, target, first)
        valid = (
            low <= distance.get(start, -1) <= high
            and ways.get(start) == 1
            and variant.private_state['route'] == route
            and _route_ok(difficulty, route)
        )
        return VariantValidation(valid, 'ok' if valid else 'invalid_route')

    def check_answer(self, answer, private_state, public_state):
        tokens = answer.strip().lower().split()
        if tokens == ['done']:
            state = public_state['current']
            moves = len(public_state['sequence'])
        else:
            commands = {token: move for move in _moves(public_state) for token in (move[0], move[1].lower())}
            if not 0 < len(tokens) <= PRESS_LIMIT or any(token not in commands for token in tokens):
                return AnswerCheckResult(
                    False,
                    0,
                    'Введите команды через пробел или завершите задачу на поле.',
                    should_finalize=False,
                )
            state = public_state['start']
            for token in tokens:
                state = _advance(state, public_state, private_state, commands[token])
            moves = len(tokens)
        if not _is_goal(public_state, state):
            return AnswerCheckResult(False, 0, 'Стрелки ещё не на цели.', should_finalize=False)
        minimum = len(private_state['route'])
        return AnswerCheckResult(
            True,
            1,
            f'Цель достигнута за {moves} ходов. Кратчайший путь: {minimum}.',
            efficient=moves == minimum,
        )

    def apply_action(self, action_type, payload, public_state, private_state):
        public = public_state
        sequence = public['sequence']
        if action_type == 'reset':
            updated = {**public, 'sequence': [], 'current': public['start']}
            return PluginActionResult(
                updated,
                private_state,
                True,
                'reset',
                'Стрелки возвращены на старт. Счётчик нажатий сохранён.',
            )
        if action_type == 'undo' and sequence:
            updated = {**public, 'sequence': sequence[:-1]}
            updated['current'] = list(tuple(_positions(updated, private_state))[-1])
            return PluginActionResult(updated, private_state, True, 'undo', 'Ход отменён.')
        op = payload.get('op_id')
        linked = public['mode'] == LINKED
        if action_type == 'apply_op' and public['presses'] < PRESS_LIMIT:
            for move in _moves(public):
                if op not in (move[0], f'drop:{move[0]}:drive'):
                    continue
                current = _advance(public['current'], public, private_state, move)
                updated = {
                    **public,
                    'current': list(current),
                    'sequence': [*sequence, move[0]],
                    'presses': public['presses'] + 1,
                }
                if linked:
                    observation = {
                        'command': move[1],
                        'before': _shown(public['current'], public['moduli']),
                        'after': _shown(current, public['moduli']),
                    }
                    updated['observations'] = [*public['observations'], observation][-24:]
                return PluginActionResult(updated, private_state, True, 'moved', f'Применено: {move[1]}.')
        return PluginActionResult(
            public, private_state, False, 'invalid_action', 'Выберите доступную команду.'
        )

    def get_display(self, public_state):
        public = public_state
        target = public['target']
        linked = public['mode'] == LINKED
        if linked:
            items, bounds = _linked_mechanism(public)
        else:
            base = 1.65
            top = base + (len(public['moduli']) - 1) * 2.95
            items = []
            for i, (modulus, value) in enumerate(zip(public['moduli'], public['current'], strict=True)):
                items.extend(
                    _clock(
                        i,
                        top - 2.95 * i,
                        modulus,
                        value,
                        target if not linked or i == 2 else None,
                        public.get('one_based', False),
                    )
                )
            bounds = SceneBounds(0.7, 10.8, 0.05, top + 1.8)
        presses = public['presses']
        solved = _is_goal(public, public['current'])
        values = _shown(public['current'], public['moduli']) if public.get('one_based') else public['current']
        readings = tuple(
            SceneCounter(f'Циферблат {index} · модуль {modulus}', str(value))
            for index, (modulus, value) in enumerate(zip(public['moduli'], values, strict=True), 1)
        )
        return SceneDescriptor(
            LINKED_TITLE if linked else TITLE,
            bounds,
            tuple(items),
            show_grid=False,
            palette=tuple(
                PaletteItem(
                    move[0], move[1], move[4], '', '#00695d', 'command', disabled=presses >= PRESS_LIMIT
                )
                for move in _moves(public)
            ),
            supports_drag_drop=False,
            counters=readings
            + (
                SceneCounter(
                    'Общая цель'
                    if public.get('shared_goal')
                    else 'Цель третьего циферблата'
                    if linked
                    else 'Общая цель',
                    str((target or public['moduli'][2]) if linked else target),
                ),
                SceneCounter('Нажатия', f'{presses} / {PRESS_LIMIT}'),
            ),
            can_submit=solved,
            submit_label='Отправить решение',
            instructions=('Нажмите кнопку команды, чтобы изменить показания.' if linked else GUIDE)
            + (
                f' Ищите маршрут за {public["challenge_steps"]} ходов с двумя удвоениями.'
                if public.get('challenge_steps')
                else ''
            ),
            answer_hint='/answer done',
        )

    def get_model_context(self, public_state):
        public = public_state
        if public['mode'] == LINKED:
            return {
                'title': LINKED_TITLE,
                'rules_known_to_participant': (
                    _linked_prompt(public['difficulty'])
                    if public.get('linked_profile') == 'parity'
                    else LINKED_PROMPT
                ),
                'moduli': public['moduli'],
                ('target_all' if public.get('shared_goal') else 'target_third'): public['target']
                or public['moduli'][2],
                'start': _shown(public['start'], public['moduli']),
                'current': _shown(public['current'], public['moduli']),
                'commands_on_first': {move[1]: move[4] for move in _moves(public)},
                'observations': public['observations'],
                'presses_remaining': max(0, PRESS_LIMIT - public['presses']),
                'hint_style': (
                    'Никаких эталонных коэффициентов или маршрута у тебя нет. Анализируй только видимые наблюдения. '
                    'Если наблюдений мало, предложи нажать +1 и записать три значения до и после. '
                    'Затем помоги сравнить разности сначала между первым и вторым циферблатами, потом между вторым и третьим циферблатами. '
                    'Если есть поправка по чётности, предложи сравнить две пробы с одинаковой чётностью входа, затем проверить остаток для другой чётности. '
                    'Если участник предлагает формулу, проверяй её по видимым парам. Не сообщай готовые формулы, '
                    'скрытые коэффициенты или маршрут даже по запросу. Давай один расчёт или опыт за раз.'
                ),
            }
        challenge_steps = public.get('challenge_steps')
        return {
            'title': TITLE,
            'moduli': public['moduli'],
            'start': public['start'],
            'current': public['current'],
            'target': public['target'],
            'notation': 'На шкале последний номер означает 0.'
            if public.get('one_based')
            else 'Шкала начинается с 0.',
            'challenge': (
                f'Маршрут за {challenge_steps} ходов содержит ровно два удвоения.'
                if challenge_steps
                else None
            ),
            'operations': {move[1]: move[4] for move in _moves(public)},
            'history': public['sequence'],
            'hint_style': (
                'Помогай решать текущий вариант. Начни с конкретного хода, расчёта или идеи из показаний задачи. '
                'Если участник уже пробовал команды, разбери его попытку и предложи, как её продолжить или исправить. '
                'Если он застрял в поиске, покажи одно состояние перед целью. При удвоении предложи группировать сдвиги по их месту относительно удвоений. '
                'Давай по одной подсказке. Не задавай контрольных вопросов о правилах и не начинай с полного маршрута. '
                'Если в условии ровно два удвоения, разложи сдвиги на блоки A, B и C. Итог будет 4x + 4A + 2B + C. '
                'Помоги найти общий сдвиг по модулям варианта и разложить его на вклады команд.'
            ),
        }

    def reference_answer(self, private_state):
        return ' '.join(private_state['route']), [f'/op drop:{item}:drive' for item in private_state['route']]


PLUGIN = ModularClocksPlugin()
