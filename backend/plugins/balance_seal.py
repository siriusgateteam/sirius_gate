"""Печать на весах — классификация конфигураций рычажных весов."""

from __future__ import annotations

import random
from dataclasses import replace
from itertools import combinations, permutations, product

from sirius_gate_toolkit import (
    AnswerCheckResult,
    DropZone,
    GeneratedVariant,
    LinePrimitive,
    PaletteItem,
    PluginActionResult,
    PluginMeta,
    PolygonPrimitive,
    SceneBounds,
    SceneCounter,
    SceneDescriptor,
    State,
    TaskPlugin,
    TextPrimitive,
    VariantValidation,
)

DISTANCES = (5, 1, 3, 4)
DISTANCE_PROFILES = (
    DISTANCES,
    (6, 1, 3, 5),
    (6, 2, 4, 5),
    (7, 1, 4, 6),
    (7, 2, 4, 6),
    (8, 1, 5, 7),
    (8, 2, 5, 7),
    (6, 1, 4, 5),
    (7, 2, 5, 6),
    (8, 2, 6, 7),
    (9, 2, 6, 8),
    (10, 2, 7, 9),
)
SECTIONS = (
    ('examples', 'Примеры с ответами'),
    ('probes', 'Карточки для проб'),
    ('controls', 'Контрольные карточки'),
)
PROMPT = (
    'Загадано правило, по которому мастерская ставит печать на некоторые карточки с весами. '
    'Изучите примеры и выясните, какие весы подходят.\n\n'
    'На каждом грузе указана масса в килограммах. Под балкой указано расстояние от груза до опоры '
    'в сантиметрах. Рисунок схематический: по наклону балки равновесие определить нельзя.\n\n'
    'Правило сочетает три признака: A — равновесие (суммы «масса × расстояние» слева и справа равны), '
    'B — общая масса слева и справа одинакова, C — единственный самый тяжёлый груз дальше от опоры, '
    'чем все остальные.\n\n'
    'Нажмите «Сделать пробу» на карточке-пробе и посмотрите, поставила ли '
    'мастерская печать. На каждой контрольной карточке выберите «Печать» или «Отклонить», '
    'затем нажмите «Сдать ответ». За наводкой обратитесь к ассистенту в чате.'
)
RULES = (
    ('(A или B) и C', lambda a, b, c: (a or b) and c),
    ('(A и B) или C', lambda a, b, c: (a and b) or c),
    ('(A или C) и не B', lambda a, b, c: (a or c) and not b),
    ('(A исключающее или B) или C', lambda a, b, c: (a != b) or c),
    ('(A и не C) исключающее или B', lambda a, b, c: (a and not c) != b),
    ('A и B и C', lambda a, b, c: a and b and c),
    ('A или B или C', lambda a, b, c: a or b or c),
    ('(A и не B) или C', lambda a, b, c: (a and not b) or c),
    ('(A или не B) и не C', lambda a, b, c: (a or not b) and not c),
    ('(A исключающее или B) и C', lambda a, b, c: (a != b) and c),
    ('(A исключающее или B) исключающее или C', lambda a, b, c: (a != b) != c),
    ('если A, то B, иначе C', lambda a, b, c: (a and b) or (not a and c)),
    ('если A, то не B, иначе C', lambda a, b, c: (a and not b) or (not a and c)),
    ('A и B и не C', lambda a, b, c: a and b and not c),
    ('A или B или не C', lambda a, b, c: a or b or not c),
    ('верны хотя бы два из A, B, C', lambda a, b, c: (a and b) or (a and c) or (b and c)),
    ('A и (не B или C)', lambda a, b, c: a and (not b or c)),
    ('A или (не B и не C)', lambda a, b, c: a or (not b and not c)),
    ('(A или B) и (B исключающее или C)', lambda a, b, c: (a or b) and (b != c)),
    ('A и (B равно C)', lambda a, b, c: a and b == c),
    ('A или (B равно C)', lambda a, b, c: a or b == c),
    ('верен ровно один из A, B, C', lambda a, b, c: int(a) + int(b) + int(c) == 1),
    ('верны ровно два из A, B, C', lambda a, b, c: int(a) + int(b) + int(c) == 2),
    ('(A или B) исключающее или (A и C)', lambda a, b, c: (a or b) != (a and c)),
    ('если A, то B и C, иначе B или C', lambda a, b, c: (b and c) if a else (b or c)),
    ('A и B', lambda a, b, c: a and b),
    ('A или B', lambda a, b, c: a or b),
    ('A и не B', lambda a, b, c: a and not b),
    ('A или не B', lambda a, b, c: a or not b),
)


# Keep rule indices stable for variants saved by older plugin versions.
LEVEL_RULES = (
    (25, 26),
    (27, 28),
    (5, 6),
    (0, 1),
    (2, 13, 14),
)
FEATURE_ORDERS = tuple(permutations(range(3)))


def _moment_gap(weights: list[int], distances: tuple[int, ...] = DISTANCES) -> int:
    left_far, left_near, right_near, right_far = weights
    left = distances[0] * left_far + distances[1] * left_near
    right = distances[2] * right_near + distances[3] * right_far
    return abs(left - right)


def _control_weights(
    pool: list[list[int]], shown: list[int], difficulty: int, rng: random.Random, distances: tuple[int, ...]
) -> list[int]:
    options = [card for card in pool if card != shown]
    if difficulty in (1, 2, 4, 5):
        options.sort(key=lambda weights: _moment_gap(weights, distances), reverse=difficulty <= 2)
        fraction = 4 if difficulty in (1, 5) else 2
        options = options[: max(1, len(options) // fraction)]
    return rng.choice(options)


def _signature(weights: list[int], distances: tuple[int, ...] = DISTANCES) -> int:
    left_far, left_near, right_near, right_far = weights
    balanced = _moment_gap(weights, distances) == 0
    equal_mass = left_far + left_near == right_near + right_far
    far_heaviest = left_far > max(left_near, right_near, right_far)
    return 4 * balanced + 2 * equal_mass + far_heaviest


def _truth_table(rule_index: int, inverted: bool = False, order=(0, 1, 2)) -> list[int]:
    rule = RULES[rule_index][1]
    return [int(rule(*(bool(code & (4 >> feature)) for feature in order)) != inverted) for code in range(8)]


def _selected_labels(public_state: State) -> dict[str, int]:
    choices = public_state.get('choices')
    if not isinstance(choices, dict):
        return {}
    return {
        card['id']: value
        for card in public_state['controls']
        if type(value := choices.get(card['id'])) is int and value in (0, 1)
    }


def _model_cards(cards: list[State], *, include_label: bool) -> list[State]:
    visible = []
    for card in cards:
        item = {'id': card['id'], 'weights': list(card['weights'])}
        if include_label and 'label' in card:
            item['label'] = card['label']
        visible.append(item)
    return visible


def _card_primitives(card: State, x: float, y: float, distances: tuple[int, ...]) -> list:
    card_id = card['id']
    verdict = card.get('label')
    label = card_id if verdict is None else f'{card_id} · {"Печать" if verdict else "Отклонено"}'
    ink = '#276041' if verdict == 1 else '#903e48' if verdict == 0 else '#47324d'
    background = '#eaf7ed' if verdict == 1 else '#f9eded' if verdict == 0 else '#f5f0f7'
    origin = x + 3.9
    primitives = [
        PolygonPrimitive(
            f'{card_id}-card',
            ((x, y), (x + 7.6, y), (x + 7.6, y + 4.12), (x, y + 4.12)),
            fill=background,
            stroke='#d5c6db',
            stroke_width=0.045,
        ),
        TextPrimitive(f'{card_id}-title', x + 3.8, y + 0.43, label, 0.47, ink, weight='bold'),
        LinePrimitive(f'{card_id}-beam', x + 0.44, y + 2.12, x + 7.05, y + 2.12, stroke='#785682'),
        PolygonPrimitive(
            f'{card_id}-pivot',
            ((origin, y + 2.14), (origin - 0.34, y + 2.86), (origin + 0.34, y + 2.86)),
            fill='#d7c8dd',
            stroke='#785682',
        ),
    ]
    for index, (distance, weight) in enumerate(zip(distances, card['weights'], strict=True)):
        position = x + (0.95, 2.45, 5.2, 6.65)[index]
        prefix = f'{card_id}-{index}'
        shape = (
            (position - 0.26, y + 1.21),
            (position + 0.26, y + 1.21),
            (position + 0.26, y + 2.03),
            (position - 0.26, y + 2.03),
        )
        primitives.extend(
            (
                PolygonPrimitive(
                    f'{prefix}-weight', shape, fill='#d9edf4', stroke='#417385', stroke_width=0.045
                ),
                TextPrimitive(f'{prefix}-mass', position, y + 1.61, f'{weight} кг', 0.40, weight='bold'),
                TextPrimitive(f'{prefix}-distance', position, y + 2.59, f'{distance} см', 0.36),
            )
        )
    return primitives


class BalanceSealPlugin(TaskPlugin):
    meta = PluginMeta(
        name='balance_seal',
        title='Печать на весах',
        version='1.7.0',
        readable_versions=('1.0.0', '1.1.0', '1.2.0', '1.3.0', '1.3.1', '1.4.0', '1.5.0', '1.6.0'),
        author='Sirius Gate Hackathon',
        description='Выведите скрытое правило мастерской по массам грузов и их расстояниям до опоры.',
        aliases=('весы',),
    )

    def generate_variant(self, difficulty: int, rng: random.Random, context: State) -> GeneratedVariant:
        distances = rng.choice(DISTANCE_PROFILES)
        rule_index = rng.choice(LEVEL_RULES[difficulty - 1])
        inverted = False
        order = rng.choice(FEATURE_ORDERS)
        truth = _truth_table(rule_index, inverted, order)
        pools: list[list[list[int]]] = [[] for _ in range(8)]
        for weights in product(range(1, 9), repeat=4):
            card_weights = list(weights)
            pools[_signature(card_weights, distances)].append(card_weights)

        accepted = [code for code in range(8) if truth[code]]
        rejected = [code for code in range(8) if not truth[code]]
        example_count = 7 - difficulty
        min_accepted = max(1, example_count - len(rejected))
        max_accepted = min(len(accepted), example_count - 1)
        accepted_count = min(max(example_count // 2, min_accepted), max_accepted)
        example_groups = [
            [*yes, *no]
            for yes in combinations(accepted, accepted_count)
            for no in combinations(rejected, example_count - accepted_count)
            if sum(len(pools[code]) - 2 for code in (*yes, *no)) >= 4
        ]
        examples = rng.choice(example_groups)
        rng.shuffle(examples)
        probes = [code for code in range(8) if code not in examples]
        rng.shuffle(probes)
        controls = list(range(8))
        rng.shuffle(controls)
        shown = [rng.choice(pool) for pool in pools]

        control_weights = {
            code: _control_weights(pools[code], shown[code], difficulty, rng, distances) for code in controls
        }
        example_weights = [(shown[code], truth[code]) for code in examples]
        extras = [
            (weights, truth[code])
            for code in examples
            for weights in pools[code]
            if weights != shown[code] and weights != control_weights[code]
        ]
        for label in (0, 1):
            matching = [card for card in extras if card[1] == label]
            take = min(2, len(matching))
            selected = rng.sample(matching, take)
            example_weights.extend(selected)
            for card in selected:
                extras.remove(card)
        example_weights.extend(rng.sample(extras, example_count + 4 - len(example_weights)))
        rng.shuffle(example_weights)

        public: State = {
            'difficulty': difficulty,
            'distances': list(distances),
            'examples': [
                {'id': f'E{i}', 'weights': weights, 'label': label}
                for i, (weights, label) in enumerate(example_weights, 1)
            ],
            'probes': [{'id': f'P{i}', 'weights': shown[code]} for i, code in enumerate(probes, 1)],
            'controls': [
                {'id': f'C{i}', 'weights': control_weights[code]} for i, code in enumerate(controls, 1)
            ],
        }
        private = {
            'rule_index': rule_index,
            'inverted': inverted,
            'feature_order': list(order),
            'probe_labels': {f'P{i}': truth[code] for i, code in enumerate(probes, 1)},
            'answers': [truth[code] for code in controls],
        }
        return GeneratedVariant(
            PROMPT, public, private, 'На каждой контрольной карточке выберите «Отклонить» или «Печать».'
        )

    def validate_variant(self, variant: GeneratedVariant, difficulty: int) -> VariantValidation:
        public, private = variant.public_state, variant.private_state
        distances = tuple(public.get('distances', DISTANCES))
        observed = public['examples'] + public['probes']
        truths = _truth_table(
            private['rule_index'], private.get('inverted', False), private.get('feature_order', (0, 1, 2))
        )
        labels_valid = all(
            card['label'] == truths[_signature(card['weights'], distances)] for card in public['examples']
        )
        labels_valid &= all(
            'label' not in card
            and private['probe_labels'].get(card['id']) == truths[_signature(card['weights'], distances)]
            for card in public['probes']
        )
        expected = [truths[_signature(card['weights'], distances)] for card in public['controls']]
        valid = (
            labels_valid
            and len(public['examples']) == 11 - difficulty
            and {card['label'] for card in public['examples']} == {0, 1}
            and {_signature(card['weights'], distances) for card in observed} == set(range(8))
            and len({tuple(card['weights']) for card in observed + public['controls']}) == len(observed) + 8
            and sorted(_signature(card['weights'], distances) for card in public['controls'])
            == list(range(8))
            and all('label' not in card for card in public['controls'])
            and expected == private['answers']
            and len(set(expected)) == 2
        )
        return VariantValidation(valid, 'ok' if valid else 'invalid_balance_cards')

    def check_answer(self, answer: str, private_state: State, public_state: State) -> AnswerCheckResult:
        answer = answer.strip().removeprefix('/answer ').strip()
        if answer.lower() == 'done':
            choices = _selected_labels(public_state)
            normalized = ''.join(str(choices.get(card['id'], '')) for card in public_state['controls'])
        else:
            normalized = ''.join(answer.split())
        expected = private_state['answers']
        if len(normalized) != len(expected) or any(symbol not in '01' for symbol in normalized):
            return AnswerCheckResult(
                False,
                0,
                'Выберите метку на каждой контрольной карточке C1–C8.',
                reason='bad_format',
                should_finalize=False,
            )
        correct_count = sum(int(symbol) == label for symbol, label in zip(normalized, expected, strict=True))
        return AnswerCheckResult(
            correct_count == len(expected),
            correct_count / len(expected),
            f'Верных меток: {correct_count} из {len(expected)}.',
        )

    def apply_action(
        self, action_type: str, payload: State, public_state: State, private_state: State
    ) -> PluginActionResult:
        if action_type == 'probe':
            code = str(payload.get('probe', '')).strip().upper()
        elif action_type == 'apply_op':
            command = str(payload.get('op_id', '')).split(':')
            code = ''
            if len(command) == 3 and command[0] == 'drop':
                _, item, zone = command
                if zone == 'test' or zone == f'probe-{item}':
                    code = item.upper()
                elif item in ('mark-0', 'mark-1'):
                    return self._mark_control(item, zone, public_state, private_state)
        else:
            return super().apply_action(action_type, payload, public_state, private_state)
        probe = next((card for card in public_state['probes'] if card['id'] == code), None)
        if probe is None or 'label' in probe:
            return PluginActionResult(
                public_state, private_state, False, 'invalid_probe', 'Выберите ещё не открытую пробу.'
            )
        verdict = private_state['probe_labels'][code]
        probes = [
            dict(card, label=verdict) if card['id'] == code else card for card in public_state['probes']
        ]
        message = f'{code} — {"печать" if verdict else "отклонено"}.'
        return PluginActionResult(
            dict(public_state, probes=probes), private_state, True, 'checked', message, code
        )

    def _mark_control(self, item: str, zone: str, public: State, private: State) -> PluginActionResult:
        label = int(item[-1])
        card_id = next(
            (card['id'] for card in public['controls'] if zone == f'mark-{card["id"]}-{label}'), None
        )
        choices = _selected_labels(public)
        if card_id is None or choices.get(card_id) == label:
            return PluginActionResult(public, private, False, 'invalid_mark', 'Выберите другую метку.')
        updated = {**choices, card_id: label}
        message = f'{card_id} — {"печать" if label else "отклонить"}.'
        return PluginActionResult(dict(public, choices=updated), private, True, 'marked', message, zone)

    def get_display(self, public_state: State) -> SceneDescriptor:
        distances = tuple(public_state.get('distances', DISTANCES))
        section_layout = []
        next_y = 0.5
        for group, title in SECTIONS:
            section_layout.append((group, title, next_y))
            rows = (len(public_state[group]) + 3) // 4
            next_y += 0.55 + 4.35 * rows
        height = next_y
        primitives = []
        zones = []
        choices = _selected_labels(public_state)
        for group, title, y in section_layout:
            primitives.append(TextPrimitive(group, 0.15, y, title, 0.44, anchor='start', weight='bold'))
            for i, card in enumerate(public_state[group]):
                left = 0.15 + 7.85 * (i % 4)
                top = y + 0.48 + 4.35 * (i // 4)
                primitives.extend(_card_primitives(card, left, top, distances))
                code = card['id']
                if group == 'probes' and 'label' not in card:
                    zones.append(
                        DropZone(
                            f'probe-{code}',
                            left + 3.8,
                            height - top - 3.52,
                            radius=1.65,
                            label='Сделать пробу',
                            accept_groups=(code,),
                        )
                    )
                if group == 'controls':
                    for label, text in enumerate(('Отклонить', 'Печать')):
                        selected = choices.get(code) == label
                        zones.append(
                            DropZone(
                                f'mark-{code}-{label}',
                                left + 2.0 + label * 3.6,
                                height - top - 3.52,
                                radius=1.55,
                                label=f'✓ {text}' if selected else text,
                                accept_groups=(f'mark-{label}',),
                                disabled=selected,
                            )
                        )

        # Координаты карточек заданы сверху вниз, ось Toolkit направлена вверх.
        canvas = []
        for primitive in primitives:
            if isinstance(primitive, LinePrimitive):
                canvas.append(replace(primitive, y1=height - primitive.y1, y2=height - primitive.y2))
            elif isinstance(primitive, PolygonPrimitive):
                canvas.append(replace(primitive, points=tuple((x, height - y) for x, y in primitive.points)))
            else:
                canvas.append(replace(primitive, y=height - primitive.y))

        remaining = [card for card in public_state['probes'] if 'label' not in card]
        return SceneDescriptor(
            title=self.meta.title,
            bounds=SceneBounds(0, 31.7, 0, height),
            primitives=tuple(canvas),
            show_grid=False,
            supports_drag_drop=False,
            palette=(
                PaletteItem('mark-0', 'Отклонить', '', '', drag_group='mark-0'),
                PaletteItem('mark-1', 'Печать', '', '', drag_group='mark-1'),
                *(
                    PaletteItem(card['id'], f'Проба {card["id"]}', '', card['id'], drag_group=card['id'])
                    for card in remaining
                ),
            ),
            drop_zones=tuple(zones),
            counters=(
                SceneCounter('Уровень', str(public_state.get('difficulty', '—'))),
                SceneCounter('Осталось проб', str(len(remaining))),
                SceneCounter('Отмечено карточек', f'{len(choices)} из 8'),
            ),
            instructions='Нажмите кнопку под нужной балкой.',
            commands=('op', 'probe'),
            can_submit=len(choices) == len(public_state['controls']),
            submit_label='Сдать ответ',
            answer_hint='На каждой контрольной карточке выберите «Отклонить» или «Печать».',
        )

    def get_model_context(self, public_state: State) -> State:
        return {
            'distance_order': list(public_state.get('distances', DISTANCES)),
            'card_layout': 'Два груза слева и два справа в порядке чтения.',
            'examples': _model_cards(public_state['examples'], include_label=True),
            'probes': _model_cards(public_state['probes'], include_label=True),
            'controls': _model_cards(public_state['controls'], include_label=False),
            'selected_labels': _selected_labels(public_state),
            'hint_style': (
                'Дай один наводящий вопрос. Предложи сравнить моменты и массы на паре видимых карточек '
                'или проверить пробу, меняющую один признак. Не выдавай формулу и метки контролей.'
            ),
        }

    def reference_answer(self, private_state: State) -> tuple[str, list[str]]:
        return (' '.join(map(str, private_state['answers'])), [])

    def debug_details(self, private_state: State) -> list[str]:
        order = private_state.get('feature_order', (0, 1, 2))
        names = str.maketrans('ABC', ''.join('ABC'[feature] for feature in order))
        rule = RULES[private_state['rule_index']][0].translate(names)
        if private_state.get('inverted'):
            rule = f'не ({rule})'
        return [f'Правило: {rule}']


PLUGIN = BalanceSealPlugin()
