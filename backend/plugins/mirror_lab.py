"""Зеркальная лаборатория — управление конечным автоматом наклонов зеркал."""

from __future__ import annotations

from collections import deque

from sirius_gate_toolkit import (
    AnswerCheckResult, CirclePrimitive, DropZone, GeneratedVariant, LinePrimitive,
    PaletteItem, SceneBounds, SceneCounter, SceneDescriptor, TaskPlugin, TextPrimitive,
    PluginActionResult, PluginMeta, VariantValidation,
)

DIRECTIONS = ((1, 0), (0, -1), (-1, 0), (0, 1))
REFLECTION = ((3, 2, 1, 0), (1, 0, 3, 2))
PROMPT = (
    'Поверните зеркала так, чтобы луч дошёл до приёмника R1. '
    'Найдите решение с минимальным числом действий. '
    'Тёмное кольцо у зеркала обозначает фиксированный наклон.'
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


def make_board(rng, count):
    x, y = 0, 11
    source = [x, y]
    mirrors = []
    branches = []
    for index in range(count):
        gap = rng.choice((2, 3))
        if index % 2 == 0:
            x += gap
            branches.append([x, y + 1])
        else:
            y -= gap
            branches.append([x - 1, y])
        mirrors.append([x, y])
    receiver = [x, y - 2] if count % 2 else [x + 2, y]
    return {'size': 14, 'source': source, 'direction': 0, 'mirrors': mirrors,
            'receivers': {'R1': receiver}, 'sensor': [], 'walls': []}, branches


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


class MirrorLabPlugin(TaskPlugin):
    meta = PluginMeta(
        name='mirror_lab', title='Зеркальная лаборатория', version='1.0.0',
        author='Sirius Gate', description='Управляйте наклонами зеркал и направляйте луч по полю.',
    )

    def generate_variant(self, difficulty, rng, context):
        board, branches = make_board(rng, (2, 4, 2, 5, 4)[difficulty - 1])
        slopes = [0] * len(board['mirrors'])
        commands = {f'M{i + 1}': ['flip', i] for i in range(len(slopes))}
        labels = {label: f'Повернуть {label}' for label in commands}
        prompt = PROMPT
        if difficulty == 2:
            fixed = rng.randrange(len(slopes))
            slopes[fixed] = 1
            del commands[f'M{fixed + 1}']
            del labels[f'M{fixed + 1}']
            board['walls'] = branches
            prompt += ' Стены поглощают луч, кольца отмечают неподвижные зеркала.'
        elif difficulty == 3:
            # Два пути к R1. Только нижний проходит через датчик.
            x = rng.choice((3, 4, 5))
            far = x + rng.choice((4, 5))
            board.update(source=[0, 6], mirrors=[[x, 6], [x, 9], [x, 2], [far, 9], [far, 2]],
                         receivers={'R1': [far, 6]}, sensor=[x + 2, 2])
            slopes = [0, 0, 0, 1, 1]
            commands = {'M1': ['flip', 0], 'M3': ['flip', 2], 'M5': ['flip', 4]}
            labels = {label: f'Повернуть {label}' for label in commands}
            prompt += (' Перед попаданием в R1 луч должен пройти через датчик Д. '
                       'Кольца отмечают неподвижные зеркала.')
        elif difficulty == 4:
            commands = {'A': ['flip', 0, 1], 'B': ['swap', 1, 2],
                        'C': ['flip', 0, 3], 'D': ['flip', 4]}
            labels = {'A': 'A · Повернуть M1 и M2', 'B': 'B · Обменять M2 и M3',
                      'C': 'C · Повернуть M1 и M4', 'D': 'D · Повернуть M5'}
            options = []
            for mask in range(32):
                initial = tuple((mask >> i) & 1 for i in range(5))
                route = shortest(board, initial, commands)
                if route and len(route) == 5:
                    options.append(initial)
            slopes = list(rng.choice(options))
            prompt += '\n\n' + '\n'.join(labels.values())
        elif difficulty == 5:
            receivers = [board['receivers']['R1'], *branches]
            rng.shuffle(receivers)
            board['receivers'] = {f'R{i}': cell for i, cell in enumerate(receivers, 1)}
            commands = {'A': ['flip', 0, 2], 'B': ['swap', 0, 1], 'C': ['set', 1, 0],
                        'D': ['if', 1, 0, 2], 'E': ['swap', 2, 3], 'F': ['set', 0, 1]}
            labels = {'A': 'A · Повернуть M1 и M3', 'B': 'B · Обменять M1 и M2',
                      'C': 'C · Установить M2 в /', 'D': 'D · Если M2 = /, повернуть M3',
                      'E': 'E · Обменять M3 и M4', 'F': 'F · Установить M1 в \\'}
            prompt = (
                'Предскажите, в какой приёмник попадёт луч после 12 команд. '
                'Выполняйте их слева направо, отслеживая наклоны зеркал на черновике. '
                'После последней команды проследите луч. Выберите приёмник и сдайте ответ.'
            )
            for _ in range(128):
                slopes = [rng.randrange(2) for _ in range(4)]
                series = list(commands) * 2
                rng.shuffle(series)
                destination = predict(board, slopes, commands, series)
                if prediction_valid(board, slopes, commands, series, destination):
                    break
            else:
                raise ValueError('Не удалось сгенерировать серию команд')
            prompt += '\n\n' + '\n'.join(labels.values()) + '\n\nСерия: ' + ' → '.join(series)
            public = {'board': board, 'slopes': slopes, 'commands': commands, 'labels': labels,
                      'series': series, 'difficulty': difficulty, 'prompt': prompt, 'selected': None}
            return GeneratedVariant(prompt, public, {'destination': destination}, '/answer done')

        public = {'board': board, 'slopes': slopes, 'commands': commands, 'labels': labels,
                  'difficulty': difficulty, 'moves': 0, 'prompt': prompt}
        route = shortest(board, slopes, commands)
        return GeneratedVariant(prompt, public, {'route': list(route), 'initial': slopes}, '/answer done')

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
        route = shortest(board, slopes, commands)
        expected_lengths = (2, 3, 3, 5)
        valid = (route is not None and len(route) == expected_lengths[difficulty - 1]
                 and list(route) == private['route'] and slopes == private['initial'])
        return VariantValidation(valid, 'ok' if valid else 'invalid_route',
                                 {'minimum_actions': len(route) if route else 0})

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
                    updated = dict(public_state, slopes=list(slopes), moves=public_state['moves'] + 1)
                    return PluginActionResult(updated, private_state, True, 'applied',
                                              public_state['labels'][label], label)
        if action_type == 'reset':
            updated = dict(public_state, slopes=list(private_state['initial']), moves=0)
            return PluginActionResult(updated, private_state, True, 'reset', 'Поле сброшено.')
        return super().apply_action(action_type, payload, public_state, private_state)

    def get_display(self, public_state):
        board = public_state['board']
        prediction = public_state['difficulty'] == 5
        primitives = []
        counters = []
        if not prediction:
            path, outcome, _, sensed = trace(board, public_state['slopes'])
            for index, ((x1, y1), (x2, y2)) in enumerate(zip(path, path[1:])):
                primitives.append(LinePrimitive(f'beam-{index}', x1, y1, x2, y2,
                                                stroke='#e89b19', stroke_width=0.12))
            counters.extend((SceneCounter('Действия', str(public_state['moves'])),
                             SceneCounter('Луч', dict(OUTCOMES)[outcome])))
            if board['sensor']:
                counters.append(SceneCounter('Датчик', 'Сработал' if sensed else 'Ожидает луч'))
        sx, sy = board['source']
        primitives.append(TextPrimitive('source', sx, sy, '→', 0.7, '#9a5700', weight='bold'))
        for index, ((x, y), slope) in enumerate(zip(board['mirrors'], public_state['slopes'], strict=True)):
            label = f'M{index + 1}'
            delta = 0.28 if slope == 0 else -0.28
            if not prediction and public_state['difficulty'] < 4 and label not in public_state['commands']:
                primitives.append(CirclePrimitive(f'fixed-{label}', x, y, 0.41,
                                                  fill='none', stroke='#47324d'))
            primitives.extend((
                LinePrimitive(label, x - 0.28, y - delta, x + 0.28, y + delta,
                              stroke='#47324d', stroke_width=0.12),
                TextPrimitive(f'name-{label}', x + 0.36, y + 0.38, label, 0.34, '#47324d'),
            ))
        for index, (x, y) in enumerate(board['walls']):
            primitives.append(TextPrimitive(f'wall-{index}', x, y, '■', 0.74, '#47324d'))
        if board['sensor']:
            x, y = board['sensor']
            primitives.append(TextPrimitive('sensor', x, y, 'Д', 0.55, '#004278', weight='bold'))
        selected = public_state.get('selected')
        for label, (x, y) in board['receivers'].items():
            text = f'✓{label}' if label == selected else label
            primitives.append(TextPrimitive(label, x, y, text, 0.5, '#276041', weight='bold'))

        buttons = board['receivers'] if prediction else public_state['commands']
        zones = tuple(
            DropZone(label, (index + 0.5) * board['size'] / len(buttons) - 0.5, -1.25,
                     radius=0.9, label=label, accept_groups=(label,), disabled=label == selected)
            for index, label in enumerate(buttons)
        )
        palette = tuple(PaletteItem(label, public_state['labels'].get(label, label),
                                    '', label, drag_group=label) for label in buttons)
        if prediction:
            counters.append(SceneCounter('Выбранный приёмник', selected or '—'))
        instructions = ('Выберите итоговый приёмник кнопкой под полем.' if prediction else
                        'Нажимайте кнопки под полем. Луч пересчитывается после каждого действия.')
        # Toolkit использует режим карточек для прямого нажатия на DropZone.
        controls = ('op', 'probe') if prediction else ('op', 'probe', 'reset')
        return SceneDescriptor(
            title=self.meta.title,
            bounds=SceneBounds(-0.5, board['size'] - 0.5, -1.9, board['size'] - 0.5),
            primitives=tuple(primitives), supports_drag_drop=False, palette=palette,
            drop_zones=zones, counters=tuple(counters), commands=controls,
            can_submit=not prediction or selected is not None, submit_label='Сдать ответ',
            instructions=instructions,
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
            context['hint_style'] = ('Дай одну наводку вопросом. Например: какое зеркало первым '
                                     'встречает луч и куда он пойдёт после поворота? Не выдавай решение.')
        return context

    def reference_answer(self, private_state):
        if 'destination' in private_state:
            label = private_state['destination']
            return '', [f'/op drop:{label}:{label}', '/answer done']
        return '', [f'/op drop:{label}:{label}' for label in private_state['route']] + ['/answer done']


PLUGIN = MirrorLabPlugin()
