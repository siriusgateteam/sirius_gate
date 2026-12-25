"""Зеркальная лаборатория — управление конечным автоматом наклонов зеркал."""

from __future__ import annotations

from collections import deque
from heapq import heappop, heappush

from sirius_gate_toolkit import (
    AnswerCheckResult, DropZone, GeneratedVariant, LinePrimitive, PolygonPrimitive,
    PaletteItem, SceneBounds, SceneCounter, SceneDescriptor, TaskPlugin, TextPrimitive,
    PluginActionResult, PluginMeta, VariantValidation,
)

DIRECTIONS = ((1, 0), (0, -1), (-1, 0), (0, 1))
REFLECTION = ((3, 2, 1, 0), (1, 0, 3, 2))
PROMPT = (
    'Поверните зеркала так, чтобы луч дошёл до приёмника R1. '
    'Найдите решение с минимальным числом действий.'
)
OUTCOMES = (('edge', 'Луч вышел за поле'), ('wall', 'Луч поглощён стеной'),
            ('cycle', 'Луч зациклился'), ('receiver', 'Луч дошёл до приёмника'))


def trace(board, slopes):
    """Вернуть видимый путь, причину остановки, приёмник и факт прохода датчика."""
    x, y = board['source']
    direction = board['direction']
    mirrors = {tuple(cell): index for index, cell in enumerate(board['mirrors'])}
    receivers = {tuple(cell): label for label, cell in board['receivers'].items()}
    walls = {tuple(cell) for cell in board['walls']}
    sensor = tuple(board['sensor'])
    path = [(x, y)]
    seen = set()
    sensed = False
    while True:
        dx, dy = DIRECTIONS[direction]
        x, y = x + dx, y + dy
        if not (0 <= x < board['size'] and 0 <= y < board['size']):
            path.append((x - dx / 2, y - dy / 2))
            return path, 'edge', None, sensed
        cell = (x, y)
        path.append(cell)
        state = (cell, direction)
        if state in seen:
            return path, 'cycle', None, sensed
        seen.add(state)
        if cell in walls:
            return path, 'wall', None, sensed
        sensed |= cell == sensor
        if cell in receivers:
            return path, 'receiver', receivers[cell], sensed
        if cell in mirrors:
            direction = REFLECTION[slopes[mirrors[cell]]][direction]


def operate(slopes, operation):
    kind, first, *rest = operation
    updated = list(slopes)
    if kind == 'flip':
        for index in (first, *rest):
            updated[index] ^= 1
    elif kind == 'swap':
        second = rest[0]
        updated[first], updated[second] = updated[second], updated[first]
    elif kind == 'set':
        updated[first] = rest[0]
    elif kind == 'if':
        if updated[first] == rest[0]:
            updated[rest[1]] ^= 1
    return tuple(updated)


def reaches(board, slopes):
    _, _, receiver, sensed = trace(board, slopes)
    return receiver == 'R1' and (not board['sensor'] or sensed)


def shortest(board, initial, commands):
    queue = deque([(tuple(initial), ())])
    visited = {tuple(initial)}
    while queue:
        slopes, route = queue.popleft()
        if reaches(board, slopes):
            return route
        for label, operation in commands.items():
            updated = operate(slopes, operation)
            if updated not in visited:
                visited.add(updated)
                queue.append((updated, (*route, label)))
    return None


def cheapest(board, initial, commands, prices):
    """Minimize total cost, breaking ties by number of actions."""
    start = tuple(initial)
    queue = [(0, 0, start, ())]
    best = {start: (0, 0)}
    while queue:
        cost, steps, slopes, route = heappop(queue)
        if best[slopes] != (cost, steps):
            continue
        if reaches(board, slopes):
            return cost, route
        for label, operation in commands.items():
            updated = operate(slopes, operation)
            score = cost + prices[label], steps + 1
            if updated not in best or score < best[updated]:
                best[updated] = score
                heappush(queue, (*score, updated, (*route, label)))
    return None, None


def reference_route(public, difficulty):
    board, slopes, commands = public['board'], public['slopes'], public['commands']
    route = shortest(board, slopes, commands)
    if not suitable_route(route, commands, difficulty) and 'prices' not in public:
        return None, None
    if 'prices' not in public:
        return len(route), route
    prices = public['prices']
    if (difficulty != 4 or route is None or set(prices) != set(commands)
            or any(type(price) is not int or not 1 <= price <= 7 for price in prices.values())):
        return None, None
    cost, economical = cheapest(board, slopes, commands, prices)
    # Even the quickest of the cheapest solutions must use more actions.
    if not suitable_route(economical, commands, difficulty) or len(economical) <= len(route):
        return None, None
    return cost, economical



BOARD_SIZE = 11
MOVE_LIMITS = ((2, 3), (3, 5), (2, 3), (5, 8))
SLOPE_SYMBOLS = ('/', '\\')


def inside(cell):
    return all(0 <= coordinate < BOARD_SIZE for coordinate in cell)


def advance(cell, direction, distance=1):
    dx, dy = DIRECTIONS[direction]
    return cell[0] + dx * distance, cell[1] + dy * distance


def sensor_board(rng):
    """Create two routes into R1. Exactly one crosses the sensor."""
    near = rng.choice((2, 3, 4))
    far = near + rng.choice((3, 4, 5))
    middle = rng.choice((4, 5, 6))
    low = middle - rng.choice((2, 3))
    high = middle + rng.choice((2, 3))
    above = rng.choice((False, True))
    turns = rng.randrange(4)

    def rotate(point):
        x, y = point
        for _ in range(turns):
            x, y = y, BOARD_SIZE - 1 - x
        return [x, y]

    mirrors = [(near, middle), (near, high), (far, high), (near, low), (far, low)]
    slopes = [0 if above else 1, 0, 1, 1, 0]
    fixed = (1, 2) if not above else (3, 4)
    order = list(range(len(mirrors)))
    rng.shuffle(order)
    sensor = (rng.randrange(near + 1, far), high if above else low)
    wall = (far, high + 1 if above else low - 1)
    decoy = (near - 1, low if not above else high)
    board = {'size': BOARD_SIZE, 'source': rotate((0, middle)), 'direction': turns,
             'mirrors': [rotate(mirrors[i]) for i in order],
             'receivers': {'R1': rotate((far, middle)), 'R2': rotate(decoy)},
             'walls': [rotate(wall)], 'sensor': rotate(sensor)}
    return board, [slopes[i] ^ (turns % 2) for i in order], [order.index(index) for index in fixed]



def make_board(rng, difficulty):
    """Build a winding, nonintersecting solution path with reserved wrong turns."""
    if difficulty == 3:
        return sensor_board(rng)
    count = rng.choice(((3, 4), (4, 5), (), (5, 6), (4, 5))[difficulty - 1])
    source = (rng.randrange(2, 9), rng.randrange(2, 9))
    heading = rng.randrange(4)
    cell, direction = source, heading
    occupied = {source}
    mirrors, solution, branches = [], [], []
    for _ in range(count):
        candidates = []
        for distance in (2, 3, 4):
            segment = [advance(cell, direction, step) for step in range(1, distance + 1)]
            if any(not inside(point) or point in occupied for point in segment):
                break
            for slope, turns in enumerate(REFLECTION):
                end = segment[-1]
                decoy = advance(end, REFLECTION[1 - slope][direction])
                continuation = advance(end, turns[direction])
                if inside(decoy) and inside(continuation) and not {decoy, continuation} & occupied:
                    candidates.append((segment, slope, turns[direction], decoy))
        if not candidates:
            return None
        segment, slope, direction, decoy = rng.choice(candidates)
        cell = segment[-1]
        mirrors.append(cell)
        branches.append(decoy)
        solution.append(slope)
        occupied.update((*segment, decoy))
    target = advance(cell, direction)
    receivers = {'R1': list(target)}
    walls = []
    if difficulty == 5:
        exits = [target, *branches]
        rng.shuffle(exits)
        receivers = {f'R{index}': list(point) for index, point in enumerate(exits, 1)}
    else:
        rng.shuffle(branches)
        if difficulty >= 2:
            receivers['R2'] = list(branches.pop())
            walls.append(list(branches.pop()))
    fixed = set(rng.sample(range(count), rng.choice((1, 2)))) if difficulty == 2 else set()
    order = list(range(len(mirrors)))
    rng.shuffle(order)
    board = {'size': BOARD_SIZE, 'source': list(source), 'direction': heading,
             'mirrors': [list(mirrors[i]) for i in order], 'receivers': receivers,
             'walls': walls, 'sensor': []}
    return board, [solution[i] for i in order], [i for i, original in enumerate(order) if original in fixed]


def command_label(label, operation):
    kind, first, *rest = operation
    mirror = f'M{first + 1}'
    if kind == 'flip':
        targets = ' и '.join([mirror, *(f'M{i + 1}' for i in rest)])
        return f'{label} — повернуть {targets}' if len(label) == 1 else f'Повернуть {mirror}'
    if kind == 'swap':
        return f'{label} — обменять {mirror} и M{rest[0] + 1}'
    symbol = SLOPE_SYMBOLS[rest[0]]
    if kind == 'set':
        return f'{label} — установить {mirror} в {symbol}'
    return f'{label} — если {mirror} = {symbol}, повернуть M{rest[1] + 1}'


def make_commands(rng, difficulty, count, fixed):
    if difficulty < 4:
        return {f'M{i + 1}': ['flip', i] for i in range(count) if i not in fixed}
    a, b, c, d, *remaining = rng.sample(range(count), count)
    if difficulty == 4:
        commands = [['flip', a, b], ['swap', b, c], ['flip', a, d], ['flip', d], ['flip', b]]
        commands.extend(['flip', i] for i in remaining)
    else:
        commands = [['flip', a, c], ['swap', a, b], ['set', b, rng.randrange(2)],
                    ['if', b, rng.randrange(2), c], ['swap', c, d],
                    ['set', remaining[0] if remaining else a, rng.randrange(2)]]
    rng.shuffle(commands)
    return {label: operation for label, operation in zip('ABCDEFGH', commands)}


def suitable_route(route, commands, difficulty):
    lower, upper = MOVE_LIMITS[difficulty - 1]
    return (route is not None and lower <= len(route) <= upper
            and (difficulty != 4 or any(commands[label][0] == 'swap' for label in route)))



def predict(board, slopes, commands, series):
    for label in series:
        slopes = operate(slopes, commands[label])
    return trace(board, slopes)[2]


def prediction_valid(board, slopes, commands, series, destination):
    return (
        len(series) == 12 and set(series) == set(commands) == set('ABCDEF')
        and destination in board['receivers']
        and destination == predict(board, slopes, commands, series)
        and destination != predict(board, slopes, commands, reversed(series))
        and destination != trace(board, slopes)[2]
    )


def cell_marker(marker_id, x, y, color, fill):
    points = ((x - 0.35, y - 0.35), (x + 0.35, y - 0.35),
              (x + 0.35, y + 0.35), (x - 0.35, y + 0.35))
    return PolygonPrimitive(marker_id, points, fill=fill, stroke=color, stroke_width=0.05)



class MirrorLabPlugin(TaskPlugin):
    meta = PluginMeta(
        name='mirror_lab', title='Зеркальная лаборатория', version='1.2.0', readable_versions=('1.0.0', '1.1.0', '1.1.1'),
        author='Sirius Gate', description='Управляйте наклонами зеркал и направляйте луч по полю.',
    )

    def generate_variant(self, difficulty, rng, context):
        for _ in range(256):
            layout = make_board(rng, difficulty)
            if layout is None:
                continue
            board, target_slopes, fixed = layout
            commands = make_commands(rng, difficulty, len(target_slopes), fixed)
            labels = {label: command_label(label, operation) for label, operation in commands.items()}
            prompt = PROMPT
            if fixed:
                prompt += ' Рамка отмечает неподвижное зеркало.'
            if difficulty >= 2 and difficulty < 5:
                prompt += ' Стена поглощает луч. R2 — ложный приёмник.'
            if difficulty == 3:
                prompt += ' Перед попаданием в R1 луч должен пройти через датчик Д.'
            if difficulty == 4:
                groups = [label for label, operation in commands.items()
                          if operation[0] == 'flip' and len(operation) > 2]
                surcharge = rng.choice(groups)
                prices = {label: rng.choice((1, 2)) for label in commands}
                prices[surcharge] = rng.choice((6, 7))
                labels = {label: f'{text} ({prices[label]} ед.)' for label, text in labels.items()}
                prompt = ('Доведите луч до R1 с минимальной суммарной стоимостью. '
                          'Каждая команда расходует указанное число единиц энергии. '
                          'Стена поглощает луч. R2 — ложный приёмник.\n\n'
                          + '\n'.join(labels.values()))
            if difficulty == 5:
                prompt = ('Определите, куда попадёт луч после 12 команд. Применяйте их слева направо '
                          'на черновике, затем выберите итоговый приёмник и сдайте ответ.\n\n'
                          + '\n'.join(labels.values()))
            for _ in range(20):
                slopes = [target if index in fixed else rng.randrange(2)
                          for index, target in enumerate(target_slopes)]
                public = {'board': board, 'slopes': slopes, 'commands': commands, 'labels': labels,
                          'difficulty': difficulty, 'prompt': prompt}
                if difficulty == 5:
                    series = list(commands) * 2
                    rng.shuffle(series)
                    destination = predict(board, slopes, commands, series)
                    if not prediction_valid(board, slopes, commands, series, destination):
                        continue
                    condition = prompt + '\n\nСерия: ' + ' → '.join(series)
                    public.update(series=series, prompt=condition, selected=None)
                    return GeneratedVariant(condition, public, {'destination': destination}, '/answer done')
                if difficulty == 4:
                    public.update(prices=prices, spent=0)
                cost, route = reference_route(public, difficulty)
                if route is None:
                    continue
                public['moves'] = 0
                private = {'route': list(route), 'initial': slopes, 'history': [], 'optimum': cost}
                return GeneratedVariant(prompt, public, private, '/answer done')
        raise ValueError('Не удалось построить проверенный вариант зеркальной лаборатории')


    def validate_variant(self, variant, difficulty):
        public, private = variant.public_state, variant.private_state
        board, slopes, commands = public['board'], public['slopes'], public['commands']
        cells = [board['source'], *board['mirrors'], *board['walls'], *board['receivers'].values()]
        if board['sensor']:
            cells.append(board['sensor'])
        if (public['difficulty'] != difficulty or len(cells) != len({tuple(cell) for cell in cells})
                or any(not 0 <= value < board['size'] for cell in cells for value in cell)
                or len(slopes) != len(board['mirrors']) or any(slope not in (0, 1) for slope in slopes)):
            return VariantValidation(False, 'invalid_board')
        if difficulty == 5:
            valid = prediction_valid(board, slopes, commands, public['series'], private['destination'])
            return VariantValidation(valid, 'ok' if valid else 'invalid_prediction',
                                     {'commands_in_series': len(public['series'])})
        cost, route = reference_route(public, difficulty)
        valid = (route is not None and list(route) == private['route']
                 and slopes == private['initial'] and cost == private.get('optimum', cost))
        if valid and difficulty != 3:
            final_slopes = slopes
            for label in route:
                final_slopes = operate(final_slopes, commands[label])
            path, _, _, _ = trace(board, final_slopes)
            valid = set(map(tuple, board['mirrors'])) <= set(path)
        return VariantValidation(valid, 'ok' if valid else 'invalid_route',
                                 {'reference_actions': len(route) if route else 0, 'optimal_cost': cost})

    def check_answer(self, answer, private_state, public_state):
        if answer.strip().removeprefix('/answer ').strip().lower() != 'done':
            return AnswerCheckResult(False, 0, 'Нажмите «Сдать ответ».', should_finalize=False)
        if public_state['difficulty'] == 5:
            selected = public_state['selected']
            if selected not in public_state['board']['receivers']:
                return AnswerCheckResult(False, 0, 'Выберите приёмник.', should_finalize=False)
            correct = selected == private_state['destination']
            feedback = 'Приёмник определён верно.' if correct else 'Выбран другой приёмник.'
            return AnswerCheckResult(correct, float(correct), feedback)
        if not reaches(public_state['board'], public_state['slopes']):
            return AnswerCheckResult(False, 0, 'Луч пока не достиг цели.',
                                     should_finalize=False)
        if 'prices' in public_state:
            efficient = public_state['spent'] == private_state['optimum']
            feedback = ('Луч достиг R1 с минимальным расходом энергии.' if efficient
                        else 'Луч достиг R1, но можно потратить меньше энергии.')
            return AnswerCheckResult(efficient, float(efficient), feedback, efficient=efficient,
                                     should_finalize=efficient)
        efficient = public_state['moves'] == len(private_state['route'])
        feedback = ('Луч достиг цели за минимальное число действий.' if efficient else
                    'Луч достиг цели. Есть решение за меньшее число действий.')
        return AnswerCheckResult(efficient, float(efficient), feedback, efficient=efficient,
                                 should_finalize=efficient)

    def apply_action(self, action_type, payload, public_state, private_state):
        if public_state['difficulty'] == 5:
            if action_type == 'apply_op':
                for label in public_state['board']['receivers']:
                    if payload.get('op_id') == f'drop:{label}:{label}':
                        return PluginActionResult(dict(public_state, selected=label), private_state,
                                                  True, 'selected', f'Выбран {label}', label)
            return super().apply_action(action_type, payload, public_state, private_state)
        if action_type == 'apply_op':
            op_id = payload.get('op_id')
            for label, operation in public_state['commands'].items():
                if op_id == f'drop:{label}:{label}':
                    slopes = operate(public_state['slopes'], operation)
                    if list(slopes) == public_state['slopes']:
                        return PluginActionResult(public_state, private_state, False, 'unchanged',
                                                  'Наклоны уже одинаковые, обмен ничего не меняет.')
                    history = [*private_state.get('history', []), public_state['slopes']]
                    updated = dict(public_state, slopes=list(slopes), moves=public_state['moves'] + 1)
                    private_state = dict(private_state, history=history)
                    if 'prices' in public_state:
                        spent = public_state['spent']
                        updated['spent'] = spent + public_state['prices'][label]
                        private_state['spent_history'] = [*private_state.get('spent_history', []), spent]
                    return PluginActionResult(updated, private_state, True, 'applied',
                                              public_state['labels'][label], label)
        if action_type == 'undo' and (history := private_state.get('history')):
            updated = dict(public_state, slopes=history[-1], moves=public_state['moves'] - 1)
            private_state = dict(private_state, history=history[:-1])
            if 'prices' in public_state:
                spent_history = private_state['spent_history']
                updated['spent'] = spent_history[-1]
                private_state['spent_history'] = spent_history[:-1]
            return PluginActionResult(updated, private_state, True, 'undone', 'Последний ход отменён.')
        if action_type == 'reset':
            updated = dict(public_state, slopes=list(private_state['initial']), moves=0)
            if 'prices' in public_state:
                updated['spent'] = 0
            return PluginActionResult(updated, dict(private_state, history=[], spent_history=[]),
                                      True, 'reset', 'Поле сброшено.')
        return super().apply_action(action_type, payload, public_state, private_state)

    def get_display(self, public_state):
        board = public_state['board']
        prediction = public_state['difficulty'] == 5
        primitives = []
        counters = []
        if not prediction:
            path, outcome, hit, sensed = trace(board, public_state['slopes'])
            for index, ((x1, y1), (x2, y2)) in enumerate(zip(path, path[1:])):
                primitives.append(LinePrimitive(f'beam-{index}', x1, y1, x2, y2,
                                                stroke='#e89b19', stroke_width=0.12))
            counters.extend((SceneCounter('Действия', str(public_state['moves'])),
                             SceneCounter('Луч', f'Луч попал в {hit}' if hit else dict(OUTCOMES)[outcome])))
            if 'prices' in public_state:
                counters.append(SceneCounter('Потрачено энергии', str(public_state['spent'])))
            if board['sensor']:
                counters.append(SceneCounter('Датчик', 'Сработал' if sensed else 'Ожидает луч'))
        else:
            hit, sensed = None, False
        sx, sy = board['source']
        arrow = ('→', '↓', '←', '↑')[board['direction']]
        primitives.append(TextPrimitive('source', sx, sy, arrow, 0.7, '#9a5700', weight='bold'))
        for index, ((x, y), slope) in enumerate(zip(board['mirrors'], public_state['slopes'], strict=True)):
            label = f'M{index + 1}'
            delta = 0.28 if slope == 0 else -0.28
            if not prediction and public_state['difficulty'] < 4 and label not in public_state['commands']:
                primitives.append(cell_marker(f'fixed-{label}', x, y, '#47324d', 'none'))
            primitives.append(LinePrimitive(label, x - 0.28, y - delta, x + 0.28, y + delta,
                                            stroke='#47324d', stroke_width=0.12))
            if prediction or public_state['difficulty'] == 4 or label not in public_state['commands']:
                primitives.append(TextPrimitive(f'name-{label}', x + 0.36, y + 0.38,
                                                label, 0.34, '#47324d'))
        for index, (x, y) in enumerate(board['walls']):
            primitives.append(TextPrimitive(f'wall-{index}', x, y, '■', 0.74, '#47324d'))
        if board['sensor']:
            x, y = board['sensor']
            color = '#276041' if sensed else '#004278'
            primitives.append(TextPrimitive('sensor', x, y, 'Д', 0.55, color, weight='bold'))
        selected = public_state.get('selected')
        for label, (x, y) in board['receivers'].items():
            color = '#276041' if prediction or label == 'R1' else '#903e48'
            if prediction or label == hit:
                fill = '#d5eedc' if label == selected else 'none'
                primitives.append(cell_marker(f'active-{label}', x, y, color, fill))
            if not prediction:
                primitives.append(TextPrimitive(label, x, y, label, 0.5, color, weight='bold'))

        buttons = board['receivers'] if prediction else public_state['commands']
        zones = []
        for index, label in enumerate(buttons):
            if prediction or public_state['difficulty'] < 4:
                x, y = board['receivers'][label] if prediction else board['mirrors'][int(label[1:]) - 1]
                zones.append(DropZone(label, x, y - 0.56, radius=0.41, label=label,
                                      accept_groups=(label,), disabled=label == selected))
            else:
                x = (index + 0.5) * board['size'] / len(buttons) - 0.5
                price = public_state.get('prices', {}).get(label)
                text = f'{label} · {price}' if price is not None else label
                zones.append(DropZone(label, x, -1.25, radius=0.69, label=text, accept_groups=(label,)))
        palette = tuple(PaletteItem(label, public_state['labels'].get(label, label),
                                    '', label, drag_group=label) for label in buttons)
        if prediction:
            counters.append(SceneCounter('Выбранный приёмник', selected or '—'))
        if prediction:
            instructions = 'Выберите итоговый приёмник на поле.'
            controls = ('op',)
        else:
            instructions = ('Применяйте команды под полем.' if public_state['difficulty'] == 4 else
                            'Нажмите на подпись зеркала на поле, чтобы повернуть его.')
            controls = ('op', 'undo', 'reset') if public_state['moves'] else ('op', 'reset')
        return SceneDescriptor(
            title=self.meta.title,
            bounds=SceneBounds(-0.5, board['size'] - 0.5,
                               -1.9 if public_state['difficulty'] == 4 else -1,
                               board['size'] - 0.25),
            primitives=tuple(primitives), supports_drag_drop=False, palette=palette,
            drop_zones=tuple(zones), counters=tuple(counters), commands=controls,
            can_submit=not prediction or selected is not None, submit_label='Сдать ответ',
            instructions=instructions, answer_hint='Когда будете готовы, нажмите «Сдать ответ».',
        )

    def get_model_context(self, public_state):
        context = dict(public_state)
        if public_state['difficulty'] == 5:
            context['hint_style'] = (
                'Помоги вести таблицу наклонов на черновике. Разбери максимум одну команду '
                'за подсказку. Не вычисляй итоговый приёмник и не проигрывай всю серию.'
            )
        else:
            path, outcome, receiver, sensed = trace(public_state['board'], public_state['slopes'])
            context['observations'] = {'path': [list(cell) for cell in path], 'outcome': outcome,
                                       'receiver': receiver, 'sensor_passed': sensed}
            context['hint_style'] = ('Если у команд есть цена, предложи сравнить суммарную стоимость двух ходов. '
                                     'Дай одну наводку вопросом. Например: какое зеркало первым '
                                     'встречает луч и куда он пойдёт после поворота? Не выдавай решение.')
        return context

    def reference_answer(self, private_state):
        if 'destination' in private_state:
            label = private_state['destination']
            return '', [f'/op drop:{label}:{label}', '/answer done']
        return '', [f'/op drop:{label}:{label}' for label in private_state['route']] + ['/answer done']


PLUGIN = MirrorLabPlugin()
