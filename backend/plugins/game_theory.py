"""Игры с полной информацией и конечным числом захватов."""

from __future__ import annotations

import math
import random
from functools import lru_cache

from sirius_gate_toolkit import (
    AnswerCheckResult,
    DropZone,
    GeneratedVariant,
    LegendItem,
    LinePrimitive,
    PaletteItem,
    PluginActionResult,
    PluginMeta,
    PointPrimitive,
    SceneBounds,
    SceneCounter,
    SceneDescriptor,
    State,
    TaskPlugin,
    TextPrimitive,
    VariantValidation,
)

MODES = (
    ('greenhouse', 'Ремонт теплицы', 'Закрывайте по две соседние разбитые секции одной панелью.'),
    ('warehouse', 'Сортировка склада', 'Занимайте по три свободные ячейки подряд одним контейнером.'),
    ('stations', 'Связь станций', 'Соединяйте свободные станции парами по линиям на схеме.'),
)
GUIDE = 'Выберите группу клеток под полем. Кто делает последний допустимый ход, побеждает.'


def _mask(cells: list[int]) -> int:
    return sum(1 << cell for cell in cells)


def _legal(moves: list[State], available: int) -> list[State]:
    return [move for move in moves if available & _mask(move['cells']) == _mask(move['cells'])]


def _solver(moves: list[State]):
    masks = tuple(_mask(move['cells']) for move in moves)

    @lru_cache(maxsize=None)
    def solve(available: int) -> tuple[bool, int]:
        reachable = [solve(available ^ mask) for mask in masks if available & mask == mask]
        if not reachable:
            return False, 0
        wins = [plies for opponent_wins, plies in reachable if not opponent_wins]
        if wins:
            return True, 1 + min(wins)
        return False, 1 + max(plies for _, plies in reachable)

    return solve


def _moves(groups: list[list[int]], cells: list[State]) -> list[State]:
    return [
        {'id': f'M{i:02}', 'cells': group, 'label': ' + '.join(cells[cell]['name'] for cell in group)}
        for i, group in enumerate(groups, 1)
    ]


def _grid(mode: str, difficulty: int, rng: random.Random) -> tuple[list[State], list[State], int, list]:
    size = 2 if mode == 'greenhouse' else 3
    if difficulty == 1:
        width, height = size * 3, 1
    elif mode == 'warehouse' and difficulty == 2:
        width, height = 6, 2
    else:
        width, height = (4 + (difficulty >= 4), 2 + (difficulty >= 3))
    cells = [
        {'name': f'{chr(65 + y)}{x + 1}', 'x': round(8 + (x - (width - 1) / 2) * 1.65, 3),
         'y': round(3.1 + ((height - 1) / 2 - y) * 1.35, 3)}
        for y in range(height) for x in range(width)
    ]
    edges = (
        [[y * width + x, y * width + x + 1] for y in range(height) for x in range(width - 1)]
        + [[y * width + x, (y + 1) * width + x] for y in range(height - 1) for x in range(width)]
    )
    groups = (
        [[y * width + x + step for step in range(size)]
         for y in range(height) for x in range(width - size + 1)]
        + [[(y + step) * width + x for step in range(size)]
           for y in range(height - size + 1) for x in range(width)]
    )
    count = len(cells) if difficulty == 1 else len(cells) - rng.randint(1, 2)
    return cells, _moves(groups, cells), _mask(rng.sample(range(len(cells)), count)), edges


def _stations(difficulty: int, rng: random.Random) -> tuple[list[State], list[State], int, list]:
    count = 6 + difficulty - 1
    cells = [
        {'name': chr(65 + i), 'x': round(8 + 4.7 * math.cos(2 * math.pi * i / count), 3),
         'y': round(3.25 + 2.45 * math.sin(2 * math.pi * i / count), 3)}
        for i in range(count)
    ]
    omitted = rng.randrange(count)
    edges = [sorted([i, (i + 1) % count]) for i in range(count) if i != omitted]
    if difficulty > 1:
        candidates = [
            sorted([omitted, (omitted + offset) % count])
            for offset in range(2, count - 1)
        ]
        edges.extend(rng.sample(candidates, min(difficulty - 1, len(candidates))))
    available = _mask(list(range(count)))
    if difficulty >= 4:
        available ^= 1 << rng.randrange(count)
    return cells, _moves(edges, cells), available, edges


def _feedback(won: bool, reliable: bool) -> AnswerCheckResult:
    if won and reliable:
        return AnswerCheckResult(True, 1, 'Вы победили. Первый ход сохранял выигрыш при любой игре робота.')
    if reliable:
        return AnswerCheckResult(False, 0, 'Первый ход был выигрышным, но дальше робот перехватил победу.')
    return AnswerCheckResult(False, 0, 'Робот выиграл. Первый ход не гарантировал победу.')


class GameTheoryPlugin(TaskPlugin):
    meta = PluginMeta(
        name='game_theory',
        title='Теория игр',
        version='1.0.0',
        author='Sirius Gate Hackathon',
        description='Выберите выигрышный первый ход и доиграйте партию против робота.',
        variants=MODES,
    )

    def generate_variant(self, difficulty: int, rng: random.Random, context: State) -> GeneratedVariant:
        requested = context.get('sub_kinds')
        modes = [key for key, _, _ in MODES if not requested or key in requested]
        mode = rng.choice(modes)
        for _ in range(64):
            cells, moves, available, edges = (
                _stations(difficulty, rng) if mode == 'stations' else _grid(mode, difficulty, rng)
            )
            solve = _solver(moves)
            legal = _legal(moves, available)
            winning = [
                move['id'] for move in legal if not solve(available ^ _mask(move['cells']))[0]
            ]
            if 0 < len(winning) < len(legal) and solve(available)[1] >= 3:
                break
        _, title, description = next(detail for detail in MODES if detail[0] == mode)
        prompt = (
            f'{title}. {description} Игроки ходят по очереди, первым ходите вы. '
            'Выбранные клетки или станции повторно использовать нельзя. '
            'Кто не может сделать ход, проигрывает. Найдите первый ход, гарантирующий победу '
            'при правильной дальнейшей игре, и доиграйте партию против робота.'
        )
        return GeneratedVariant(
            prompt,
            {'mode': mode, 'title': title, 'cells': cells, 'edges': edges, 'moves': moves,
             'available': available, 'initial': available, 'history': [], 'winner': None},
            {'winning_openings': winning},
            GUIDE,
        )

    def validate_variant(self, variant: GeneratedVariant, difficulty: int) -> VariantValidation:
        public = variant.public_state
        solve = _solver(public['moves'])
        legal = _legal(public['moves'], public['initial'])
        winners = [
            move['id'] for move in legal if not solve(public['initial'] ^ _mask(move['cells']))[0]
        ]
        valid = (
            0 < len(winners) < len(legal)
            and solve(public['initial'])[1] >= 3
            and winners == variant.private_state['winning_openings']
        )
        return VariantValidation(valid, 'ok' if valid else 'no_strategic_choice')

    def check_answer(self, answer: str, private_state: State, public_state: State) -> AnswerCheckResult:
        return AnswerCheckResult(
            False, 0, 'Сделайте ход на поле и доиграйте партию.', should_finalize=False,
        )

    def apply_action(self, action_type: str, payload: State, public_state: State,
                     private_state: State) -> PluginActionResult:
        available = public_state['available']
        moves = public_state['moves']
        raw = payload.get('op_id')
        pieces = raw.split(':') if isinstance(raw, str) else []
        move = next((item for item in _legal(moves, available)
                     if pieces == ['drop', item['id'], item['id']]), None)
        if action_type != 'apply_op' or public_state['winner'] is not None or move is None:
            return PluginActionResult(public_state, private_state, False, 'invalid_move',
                                      'Выберите ход из оставшихся вариантов.')

        history = [*public_state['history'], {'player': 'Вы', 'move': move['id'], 'label': move['label']}]
        available ^= _mask(move['cells'])
        replies = _legal(moves, available)
        message = f"Вы заняли {move['label']}."
        winner = None
        if not replies:
            winner = 'participant'
        else:
            solve = _solver(moves)

            def reply_priority(reply: State) -> tuple[bool, int]:
                participant_wins, plies = solve(available ^ _mask(reply['cells']))
                return participant_wins, -plies if participant_wins else plies

            reply = min(replies, key=reply_priority)
            available ^= _mask(reply['cells'])
            history.append({'player': 'Робот', 'move': reply['id'], 'label': reply['label']})
            message += f" Робот занял {reply['label']}."
            if not _legal(moves, available):
                winner = 'robot'

        reliable = history[0]['move'] in private_state['winning_openings']
        evaluation = _feedback(winner == 'participant', reliable) if winner else None
        if evaluation:
            message += f' {evaluation.feedback}'
        return PluginActionResult(
            dict(public_state, available=available, history=history, winner=winner),
            private_state, True, 'played', message, move['id'], winner is not None, evaluation,
        )

    def get_display(self, public_state: State) -> SceneDescriptor:
        cells, available = public_state['cells'], public_state['available']
        history = public_state['history']
        playable = _legal(public_state['moves'], available) if not public_state['winner'] else []
        base = 1.3 + math.ceil(len(playable) / 4) * 0.88
        primitives = [
            LinePrimitive(f'edge-{i}', cells[a]['x'], base + cells[a]['y'], cells[b]['x'], base + cells[b]['y'],
                          stroke='#a6a0ad', stroke_width=0.07)
            for i, (a, b) in enumerate(public_state['edges'])
        ]
        occupied = {}
        moves = {move['id']: move for move in public_state['moves']}
        for event in history:
            for index in moves[event['move']]['cells']:
                occupied[index] = '#b7e5df' if event['player'] == 'Вы' else '#f0d7b8'
        for i, cell in enumerate(cells):
            x, y = cell['x'], base + cell['y']
            fill = occupied.get(i, '#ffffff' if available & (1 << i) else '#e3dfe7')
            primitives.extend((
                PointPrimitive(f'cell-{i}', x, y, radius=0.47, fill=fill, stroke='#755783', stroke_width=0.055),
                TextPrimitive(f'label-{i}', x, y, cell['name'], 0.36, weight='bold'),
            ))
        zones = tuple(
            DropZone(move['id'], 2.05 + (i % 4) * 3.95, base - 0.55 - (i // 4) * 0.88,
                     radius=1.8, label=move['label'], accept_groups=(move['id'],))
            for i, move in enumerate(playable)
        )
        return SceneDescriptor(
            title=public_state['title'],
            bounds=SceneBounds(0, 16, 0, base + 6.1),
            primitives=tuple(primitives),
            show_grid=False,
            palette=tuple(PaletteItem(move['id'], move['label'], '', '', drag_group=move['id']) for move in playable),
            drop_zones=zones,
            legend=(
                LegendItem('Свободно', '#ffffff'),
                LegendItem('Ваши клетки', '#b7e5df'),
                LegendItem('Клетки робота', '#f0d7b8'),
            ),
            supports_drag_drop=False,
            counters=(
                SceneCounter('Допустимые ходы', str(len(playable))),
                SceneCounter('Последний ход',
                             f"{history[-1]['player']} · {history[-1]['label']}" if history else 'Ваш первый ход'),
            ),
            commands=('op',),
            answer_hint=GUIDE,
        )

    def get_model_context(self, public_state: State) -> State:
        return {
            'title': public_state['title'],
            'available': [cell['name'] for i, cell in enumerate(public_state['cells'])
                          if public_state['available'] & (1 << i)],
            'legal_moves': [move['label'] for move in _legal(public_state['moves'], public_state['available'])],
            'history': public_state['history'],
            'hint_style': 'Предложи проверить один ответ робота или сравнить независимые группы. Не называй эталонный ход.',
        }

    def debug_details(self, private_state: State) -> list[str]:
        return ['Выигрышные первые ходы: ' + ', '.join(private_state['winning_openings'])]


PLUGIN = GameTheoryPlugin()
