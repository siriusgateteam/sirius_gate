"""Плагин SiriusGate Toolkit «Маяки: ночные врата» (beacon_geometry).

Многоэтапная головоломка. На уровне N нужно пройти N+1 врат. У каждых врат своё скрытое
правило, по которому буй доволен светом, и цель строится на решениях прошлых врат.
Подсказки ассистента лежат в HINTS: первая раскрывает хитрость врат, вторая даёт метод,
третья помогает проверить себя.
"""

from __future__ import annotations

import math
import random
import re

from sirius_gate_toolkit import (
    TOOLKIT_VERSION, AnswerCheckResult, ArcPrimitive, CirclePrimitive, DropZone, EllipsePrimitive,
    GeneratedVariant, LegendItem, LinePrimitive, PaletteItem, PluginActionResult, PluginMeta,
    PointPrimitive, PolygonPrimitive, SceneBounds, SceneCounter, SceneDescriptor, SectorPrimitive,
    State, TaskPlugin, TextPrimitive, VariantValidation,
)

SIZES = (6, 6, 7, 8, 8)  # число маяков и буёв по уровням
COLORS = (('P1', '#d99a1e'), ('P2', '#c2487a'))
ZONE_COLORS = ('#004278', '#4bbecf', '#765184', '#4f9d79', '#c45147', '#8e7c99', '#2f6f8f', '#9a6b2f')

# Врата: (название, модуль сигнала, загадка смотрителя). Загадка видна участнику, правило нет.
GATES = (
    ('Двойной свет', 2, '«Один огонь указывает путь. Два ослепляют».'),
    ('Память тёзок', 2, '«Каждый буй помнит своего тёзку: горел ли тот в прошлую ночь».'),
    ('Вывернутые линзы', 2, '«Туман вывернул линзы. И просыпается тот, чей тёзка вчера спал».'),
    ('Счёт до трёх', 3, '«Море выучило три числа. Буй повторяет, сколько вчерашних огней его касалось».'),
    ('Чужие линзы', 3, '«Линзы передали по кругу. А память буёв читается с конца».'),
    ('Обратный ход', 3, '«Шестерни крутятся назад, и две последние ночи сливаются в одну».'),
)

# Лестницы подсказок: [хитрость, метод, проверка].
HINTS: tuple[tuple[str, str, str], ...] = (
    (
        'Хитрость этих врат: буй зелёный, только если до него дотягивается НЕЧЁТНОЕ число огней. '
        'Два огня гасят друг друга.',
        'Выберите буй, который освещают меньше всего маяков: там должен гореть ровно один из них '
        '(или нечётное их число). Разберите эти случаи и переходите к соседним буям.',
        'Переключение одного маяка меняет цвет ровно тех буёв, что в его зоне. Выпишите эти наборы '
        'и подберите такие, чтобы каждый буй переключился нечётное число раз.',
    ),
    (
        'Хитрость: правило «нечётное число огней» осталось, но хотят света не все. Буй Tk должен получить '
        'нечётный сигнал только тогда, когда маяк Sk горел в прошлых вратах (смотрите журнал). Остальным нужен чётный.',
        'Сначала выпишите желаемый цвет сигнала для каждого буя: 1 или 0. Затем для каждого буя запишите '
        'равенство: сумма неизвестных его маяков даёт это число по чётности.',
        'Складывайте два равенства: общие неизвестные пропадают, потому что дважды равно нулю. '
        'Так исключайте по одной неизвестной.',
    ),
    (
        'Хитрость: линзы вывернуты. Маяк освещает всё ВНЕ своей нарисованной зоны. А нечётный сигнал '
        'нужен буям Tk, чей маяк Sk в прошлых вратах был ВЫКЛЮЧЕН.',
        'Не переписывайте все зоны. Если горит чётное число маяков, «вне зоны» по чётности совпадает с '
        '«внутри зоны»; если нечётное, всё переворачивается. Решите оба случая и отбросьте противоречивый.',
        'После решения посчитайте включённые маяки: их чётность должна совпасть с выбранным случаем.',
    ),
    (
        'Хитрость: теперь сигнал считается по остатку от деления на 3, у маяка сила 1 или 2. Буй Tk хочет '
        'остаток, равный числу маяков из прошлых врат, в чьих обычных зонах он лежит.',
        'Неизвестная каждого маяка: 0, 1 или 2. Прибавить равенство дважды значит вычесть его. '
        'Начните с буя с самым коротким равенством.',
        'Выразите всё через одну или две неизвестные и переберите только их три значения.',
    ),
    (
        'Хитрость: маяк Sk светит по зоне следующего по номеру маяка (последний берёт зону S1). '
        'Буй T1 хочет силу последнего маяка из прошлых врат, T2 предпоследнего и так далее.',
        'Перенумеруйте столбцы: в равенствах прошлых врат замените зону S2 на неизвестную маяка S1, '
        'зону S3 на S2 и так по кругу. Дальше исключайте как раньше по модулю 3.',
        'Проверьте один буй: найдите маяки, чьи СЛЕДУЮЩИЕ по номеру зоны его содержат, и сложите силы.',
    ),
    (
        'Хитрость: круг повернулся назад, маяк Sk светит по зоне предыдущего (S1 берёт зону последнего). '
        'Буй Tk хочет остаток суммы сил маяка Sk из двух прошлых врат по модулю 3.',
        'Сначала сложите две последние записи журнала по модулю 3: это правые части. '
        'Потом соберите равенства с зонами, сдвинутыми назад.',
        'Если два равенства отличаются одной-двумя неизвестными, вычтите их: так система тает быстрее всего.',
    ),
)


def _covers(site: State, target: State) -> bool:
    dx, dy = target['x'] - site['x'], target['y'] - site['y']
    if math.hypot(dx, dy) > site['r']:
        return False
    if site['shape'] == 'circle':
        return True
    return (math.degrees(math.atan2(dy, dx)) - site['start']) % 360 <= 120


def _clear_cut(site: State, x: int, y: int) -> bool:
    """Точка не лежит у самой границы зоны: ответ виден по чертежу."""
    dx, dy = x - site['x'], y - site['y']
    if abs(math.hypot(dx, dy) - site['r']) < 0.2:
        return False
    if site['shape'] == 'circle' or not (dx or dy):
        return bool(dx or dy)
    angle = math.degrees(math.atan2(dy, dx))
    return all(abs((angle - edge + 180) % 360 - 180) > 4 for edge in (site['start'], site['start'] + 120))


def _solve(columns: list[list[int]], rhs: list[int], mod: int) -> list[int] | None:
    """Метод Гаусса для квадратной системы; None, если решение не единственно."""
    n = len(rhs)
    rows = [[columns[j][i] % mod for j in range(n)] + [rhs[i] % mod] for i in range(n)]
    for col in range(n):
        pivot = next((r for r in range(col, n) if rows[r][col]), None)
        if pivot is None:
            return None
        rows[col], rows[pivot] = rows[pivot], rows[col]
        inverse = pow(rows[col][col], -1, mod)
        rows[col] = [v * inverse % mod for v in rows[col]]
        for r in range(n):
            if r != col and rows[r][col]:
                factor = rows[r][col]
                rows[r] = [(a - factor * b) % mod for a, b in zip(rows[r], rows[col], strict=True)]
    return [row[n] for row in rows]


def _gate_system(gate: int, base: list[list[int]], solved: list[list[int]]) -> tuple[list[list[int]], list[int]]:
    n = len(base)
    if gate == 0:
        return base, [1] * n
    if gate == 1:
        return base, list(solved[0])
    if gate == 2:
        return [[1 - v for v in col] for col in base], [1 - v for v in solved[1]]
    if gate == 3:
        return base, [sum(base[j][i] for j in range(n) if solved[2][j]) % 3 for i in range(n)]
    if gate == 4:
        return [base[(j + 1) % n] for j in range(n)], solved[3][::-1]
    return [base[(j - 1) % n] for j in range(n)], [(a + b) % 3 for a, b in zip(solved[3], solved[4], strict=True)]


def _chain(base: list[list[int]], gates: int) -> list[State] | None:
    solved: list[list[int]] = []
    chain: list[State] = []
    for gate in range(gates):
        columns, rhs = _gate_system(gate, base, solved)
        mod = GATES[gate][1]
        solution = _solve(columns, rhs, mod)
        if solution is None or not any(rhs) or sum(1 for v in solution if v) < 2:
            return None
        solved.append(solution)
        chain.append({'mod': mod, 'columns': columns, 'rhs': rhs,
                      'layout': {f'S{j + 1}': f'P{v}' for j, v in enumerate(solution) if v}})
    return chain


def _satisfied(rule: State, placements: dict[str, str], n: int) -> list[str]:
    result = []
    for i in range(n):
        signal = sum(int(p[1]) * rule['columns'][int(s[1:]) - 1][i] for s, p in placements.items())
        if signal % rule['mod'] == rule['rhs'][i]:
            result.append(f'T{i + 1}')
    return result


def _beacons(mod: int, n: int) -> list[State]:
    return [{'id': f'P{p}', 'label': f'Огонь силы {p}', 'power': p, 'limit': n} for p in range(1, mod)]


def _format(layout: dict[str, str]) -> str:
    return ', '.join(f'{p}@{s}' for s, p in sorted(layout.items()))


def _zone_text(site: State) -> str:
    shape = 'круг' if site['shape'] == 'circle' else f'сектор {site["start"]}°..{site["start"] + 120}°'
    return f'{shape}, радиус {site["r"]}'


class BeaconGeometryPlugin(TaskPlugin):
    meta = PluginMeta(
        name='beacon_geometry',
        title='Маяки: ночные врата',
        version='3.0.0',
        author='Команда ИТ-специалитета Университета «Сириус»',
        description='Многоэтапная головоломка: от 2 до 6 врат со скрытыми правилами света.',
        toolkit_version=TOOLKIT_VERSION,
        default_weight=10,
        aliases=('beacons', 'маяки'),
    )

    def generate_variant(self, difficulty: int, rng: random.Random, context: State) -> GeneratedVariant:
        if not 1 <= difficulty <= 5:
            raise ValueError('Уровень сложности должен быть от 1 до 5.')
        n, gates = SIZES[difficulty - 1], difficulty + 1
        grid = [(x, y) for x in range(1, 10) for y in range(1, 7)]
        for _ in range(4000):
            reef = {'cx': rng.choice((4, 5, 6)), 'cy': rng.choice((3, 4))}
            inside = [(x, y) for x, y in grid if ((x - reef['cx']) / 1.3) ** 2 + ((y - reef['cy']) / 0.9) ** 2 <= 1]
            free = [p for p in grid if p not in inside]
            rng.shuffle(free)
            sites = []
            for j, (x, y) in enumerate(sorted(free[:n])):
                shape = 'circle' if j == 0 else 'sector' if j == 1 else rng.choice(('circle', 'sector'))
                sites.append({'id': f'S{j + 1}', 'x': x, 'y': y, 'shape': shape, 'blocked': False,
                              'r': rng.choice((2.5, 3.2, 3.8)) if shape == 'circle' else rng.choice((4.6, 5.6)),
                              'start': rng.choice((-60, 30, 120, 210))})
            pool = [p for p in free[n:] if all(_clear_cut(s, *p) for s in sites)]
            if len(pool) < n:
                continue
            chain = None
            # Для одной расстановки маяков пробуем много наборов буёв.
            for _pick in range(60):
                chosen = sorted(rng.sample(pool, n))
                targets = [{'id': f'T{i + 1}', 'x': x, 'y': y} for i, (x, y) in enumerate(chosen)]
                base = [[int(_covers(site, t)) for t in targets] for site in sites]
                if all(1 <= sum(col) <= n - 2 for col in base) and sum(sum(col) == 1 for col in base) <= 1:
                    chain = _chain(base, gates)
                if chain is not None:
                    break
            if chain is None:
                continue
            bx, by = inside[0]
            sites.append({'id': f'S{n + 1}', 'x': bx, 'y': by, 'shape': 'circle', 'r': 0, 'start': 0,
                          'blocked': True})
            public = {'difficulty': difficulty, 'gates': gates, 'gate': 0, 'solved': False, 'sites': sites,
                      'targets': targets, 'reef': reef, 'placements': {}, 'satisfied': [], 'log': [],
                      'beacons': _beacons(2, n)}
            private = {'chain': chain, 'history': [],
                       'reference_answer': ' | '.join(_format(g['layout']) for g in chain)}
            prompt = (
                f'Уровень {difficulty}. «Ночные врата»: пройдите {gates} врат. Ставьте огни на маяки S так, '
                f'чтобы ВСЕ {n} буёв T стали зелёными. Почему буй зеленеет, не сказано: у каждых врат своя '
                'тайна, а от смотрителя осталась лишь загадка. Зоны маяков нарисованы пунктиром. Когда все буи '
                'зелёные, врата открываются сами, расстановка записывается в журнал, и он понадобится дальше. '
                'На последних вратах отправьте /answer done. Застряли — спросите ассистента.\n'
                f'Загадка первых врат: {GATES[0][2]}'
            )
            return GeneratedVariant(prompt=prompt, public_state=public, private_state=private,
                                    response_hint='/answer done после открытия последних врат')
        raise RuntimeError(f'Не удалось сгенерировать вариант уровня {difficulty}.')

    def validate_variant(self, variant: GeneratedVariant, difficulty: int) -> VariantValidation:
        chain = variant.private_state.get('chain') or []
        if len(chain) != difficulty + 1:
            return VariantValidation(False, 'wrong_gate_count')
        for rule in chain:
            n = len(rule['rhs'])
            if _solve(rule['columns'], rule['rhs'], rule['mod']) is None:
                return VariantValidation(False, 'not_unique')
            if len(_satisfied(rule, rule['layout'], n)) != n:
                return VariantValidation(False, 'reference_fails')
        return VariantValidation(True, 'ok')

    def check_answer(self, answer: str, private_state: State, public_state: State) -> AnswerCheckResult:
        chain = private_state['chain']
        cleaned = answer.strip()
        if cleaned.casefold() in {'done', 'готово', 'submit'}:
            correct = bool(public_state.get('solved'))
            passed = len(public_state.get('log') or [])
        else:
            passed = 0
            parts = cleaned.split('|')
            for rule, part in zip(chain, parts, strict=False):
                pairs = re.findall(r'(P[12])\s*@\s*(S\d+)', part.upper())
                if {s: p for p, s in pairs} != rule['layout'] or len(pairs) != len(rule['layout']):
                    break
                passed += 1
            correct = passed == len(chain) == len(parts)
        return AnswerCheckResult(
            correct=correct,
            continuous_score=1.0 if correct else round(0.8 * passed / len(chain), 3),
            feedback='Все врата открыты. Путь свободен!' if correct
            else f'Открыто врат: {passed} из {len(chain)}. Нужно пройти все.',
            reason='all_gates_open' if correct else 'gates_closed',
            efficient=correct,
        )

    def apply_action(
        self, action_type: str, payload: State, public_state: State, private_state: State
    ) -> PluginActionResult:
        placements = dict(public_state['placements'])
        history = list(private_state.get('history') or [])

        def refuse(reason: str, message: str) -> PluginActionResult:
            return PluginActionResult(public_state=public_state, private_state=private_state,
                                      accepted=False, reason=reason, message=message)

        if public_state.get('solved'):
            return refuse('already_solved', 'Все врата открыты. Отправьте /answer done.')
        if action_type == 'undo':
            if not history:
                return refuse('nothing_to_undo', 'В этих вратах нечего отменять.')
            return self._commit(history.pop(), history, public_state, private_state, 'Ход отменён.', 'undo')
        if action_type == 'reset':
            if not placements:
                return refuse('already_empty', 'Поле уже пустое.')
            history.append(placements)
            return self._commit({}, history, public_state, private_state, 'Все огни погашены.', 'reset')
        if action_type != 'apply_op':
            return refuse('action_not_supported', 'Используйте перетаскивание, /op, /undo или /reset.')

        op = str(payload.get('op_id') or '').strip()
        parts = op.split(':')
        verb = parts[0].lower()
        sites = {s['id']: s for s in public_state['sites']}
        updated = dict(placements)
        if verb == 'drop' and len(parts) == 3:
            beacon, site = parts[1].upper(), parts[2].upper()
            if site not in sites or beacon not in {b['id'] for b in public_state['beacons']}:
                return refuse('unknown_target', f'Неизвестный огонь или маяк: {op}.')
            if sites[site]['blocked']:
                return refuse('blocked_by_interference', f'{site} стоит на рифе: зажечь огонь нельзя.')
            if updated.get(site) == beacon:
                return refuse('no_change', 'Этот огонь уже горит.')
            updated[site] = beacon
        elif verb == 'move' and len(parts) == 3:
            source, dest = parts[1].upper(), parts[2].upper()
            if source not in updated or dest not in sites or sites[dest]['blocked'] or source == dest:
                return refuse('blocked_target', 'Так перенести огонь нельзя.')
            updated[dest] = updated.pop(source)
        elif verb == 'remove' and len(parts) == 2:
            if updated.pop(parts[1].upper(), None) is None:
                return refuse('site_already_empty', 'Здесь огонь не горит.')
        else:
            return refuse('invalid_op_format', 'Формат: /op drop:P1:S1, /op move:S1:S2 или /op remove:S1.')
        history.append(placements)
        return self._commit(updated, history, public_state, private_state, 'Море отозвалось.', op)

    def _commit(self, placements, history, public_state, private_state, message, op) -> PluginActionResult:
        chain, gate = private_state['chain'], public_state['gate']
        n = len(chain[0]['rhs'])
        lit = _satisfied(chain[gate], placements, n)
        public = {**public_state, 'placements': placements, 'satisfied': lit}
        if len(lit) == n:
            public['log'] = [*public_state['log'], _format(placements)]
            if gate + 1 == len(chain):
                public['solved'] = True
                message = 'Последние врата открыты! Отправьте /answer done.'
            else:
                following = chain[gate + 1]
                public.update(gate=gate + 1, placements={}, beacons=_beacons(following['mod'], n),
                              satisfied=_satisfied(following, {}, n))
                history = []
                message = (f'Врата «{GATES[gate][0]}» открыты, ночь записана в журнал. '
                           f'Новая загадка: {GATES[gate + 1][2]}')
        return PluginActionResult(public_state=public, private_state={**private_state, 'history': history},
                                  accepted=True, reason='ok', message=message, normalized_input=op)

    def get_display(self, public_state: State) -> SceneDescriptor:
        gate, gates = public_state['gate'], public_state['gates']
        sites, targets = public_state['sites'], public_state['targets']
        placements, lit = public_state['placements'], set(public_state['satisfied'])
        reef = public_state['reef']
        name, _mod, riddle = GATES[gate]

        items = [
            PolygonPrimitive(id='sea', points=((0.2, 0.3), (9.8, 0.3), (9.8, 6.8), (0.2, 6.8)),
                             fill='rgba(0, 66, 120, 0.07)', stroke='#004278', stroke_width=0.04),
            EllipsePrimitive(id='reef', cx=reef['cx'], cy=reef['cy'], rx=1.3, ry=0.9, rotation=0.0,
                             fill='rgba(142, 124, 153, 0.28)', stroke='#765184', stroke_width=0.05,
                             dashed=True, label='Риф'),
        ]
        for index, site in enumerate(s for s in sites if not s['blocked']):
            on = site['id'] in placements
            color = dict(COLORS)[placements[site['id']]] if on else ZONE_COLORS[index]
            fill = 'rgba(217, 154, 30, 0.14)' if on else 'rgba(0, 66, 120, 0.02)'
            width = 0.07 if on else 0.03
            if site['shape'] == 'circle':
                items.append(CirclePrimitive(id=f'zone-{site["id"]}', cx=site['x'], cy=site['y'], r=site['r'],
                                             fill=fill, stroke=color, stroke_width=width, dashed=not on))
            else:
                items.append(SectorPrimitive(id=f'zone-{site["id"]}', cx=site['x'], cy=site['y'], r=site['r'],
                                             start_angle=site['start'], end_angle=site['start'] + 120,
                                             fill=fill, stroke=color, stroke_width=width))
            if on:
                items.append(ArcPrimitive(id=f'glow-{site["id"]}', cx=site['x'], cy=site['y'], r=0.55,
                                          start_angle=0, end_angle=359, stroke=color, stroke_width=0.12))
        # Ряд врат над морем: пройденные зелёные, текущие золотые.
        step = 0.8
        left = 5.0 - step * (gates - 1) / 2
        for k in range(gates):
            done = k < len(public_state['log'])
            if k:
                items.append(LinePrimitive(id=f'path-{k}', x1=left + step * (k - 1), y1=7.35, x2=left + step * k,
                                           y2=7.35, stroke='#8e7c99', stroke_width=0.05, dashed=not done))
            items.append(PointPrimitive(id=f'gate-{k}', x=left + step * k, y=7.35, radius=0.2,
                                        fill='#4f9d79' if done else '#d99a1e' if k == gate else '#c8bdd0',
                                        stroke='#ffffff', stroke_width=0.05, tooltip=f'Врата {k + 1}'))
        items.append(TextPrimitive(id='gate-title', x=5.0, y=7.78, text=f'Врата {gate + 1}: {name}',
                                   font_size=0.34, fill='#765184', weight='600'))
        for t in targets:
            ok = t['id'] in lit
            items.append(PointPrimitive(id=f'target-{t["id"]}', x=t['x'], y=t['y'], radius=0.24, label=t['id'],
                                        fill='#4f9d79' if ok else '#e5857b', stroke='#ffffff', stroke_width=0.07,
                                        tooltip=f'Буй {t["id"]}: {"доволен" if ok else "недоволен"}'))
        zones = []
        for site in sites:
            sid, beacon = site['id'], placements.get(site['id'])
            zones.append(DropZone(id=sid, x=site['x'], y=site['y'], radius=0.4, label=sid,
                                  accept_groups=('beacon',), occupied_by=sid if beacon else None,
                                  disabled=site['blocked']))
            items.append(PointPrimitive(
                id=f'site-{sid}', x=site['x'], y=site['y'], radius=0.3 if beacon else 0.15,
                fill=dict(COLORS)[beacon] if beacon else '#c45147' if site['blocked'] else '#48304d',
                stroke='#ffffff', stroke_width=0.06, label=beacon, draggable=bool(beacon),
                drag_id=sid if beacon else None, drag_group='beacon' if beacon else None,
                tooltip=f'Маяк {sid}: ' + ('на рифе' if site['blocked'] else _zone_text(site))))
            items.append(TextPrimitive(id=f'label-{sid}', x=site['x'], y=site['y'] - 0.5, text=sid,
                                       font_size=0.28, fill='#765184', weight='600'))
        journal = tuple(f'Журнал, ночь {i + 1}: {entry}' for i, entry in enumerate(public_state['log']))
        coverage = tuple(
            f'{s["id"]} ({_zone_text(s)}): ' + ', '.join(t['id'] for t in targets if _covers(s, t))
            for s in sites if not s['blocked'])
        return SceneDescriptor(
            title='Маяки: ночные врата',
            bounds=SceneBounds(0.0, 10.0, 0.0, 8.0),
            primitives=tuple(items),
            show_grid=True,
            grid_step=1.0,
            drop_zones=tuple(zones),
            palette=tuple(
                PaletteItem(id=b['id'], label=b['label'], subtitle='Перетащите на маяк', badge=b['id'],
                            color=dict(COLORS)[b['id']], drag_group='beacon', remaining=b['limit'] - len(placements),
                            disabled=public_state['solved'])
                for b in public_state['beacons']),
            counters=(
                SceneCounter(label='Врата', value=f'{len(public_state["log"])} / {gates} открыто'),
                SceneCounter(label='Довольных буёв', value=f'{len(lit)} / {len(targets)}',
                             tone='success' if len(lit) == len(targets) else 'warning'),
            ),
            legend=(
                LegendItem(label='Буй недоволен', color='#e5857b', shape='circle'),
                LegendItem(label='Буй доволен', color='#4f9d79', shape='circle'),
                LegendItem(label='Риф', color='#765184', shape='square'),
            ),
            supports_drag_drop=True,
            can_submit=public_state['solved'],
            submit_label='Войти во врата',
            submit_answer='done',
            commands=('op', 'undo', 'reset', 'done'),
            instructions=f'Загадка смотрителя: {riddle}' + ('' if not journal else ' ' + '; '.join(journal) + '.'),
            answer_hint='/answer done',
            extra_meta=(f'Уровень {public_state["difficulty"]} из 5', *journal, 'Нарисованные зоны:', *coverage),
        )

    def get_model_context(self, public_state: State) -> State:
        gate = public_state['gate']
        return {
            'task_type': 'beacon_gates',
            'difficulty': public_state['difficulty'],
            'gate': gate + 1,
            'gates_total': public_state['gates'],
            'riddle': GATES[gate][2],
            'journal': public_state['log'],
            'current_placements': public_state['placements'],
            'satisfied_targets': public_state['satisfied'],
            'drawn_zones': {
                s['id']: [t['id'] for t in public_state['targets'] if _covers(s, t)]
                for s in public_state['sites'] if not s['blocked']
            },
            'tutorNotes': {
                'for_assistant_only': (
                    'На каждый вопрос участника давай ровно одну следующую подсказку из steps, по порядку. '
                    'Первая раскрывает хитрость текущих врат. Можно пересказать её своими словами и ответить '
                    'на уточнение, но не называй расстановку и не говори о следующих вратах.'
                ),
                'steps': list(HINTS[gate]),
            },
        }

    def reference_answer(self, private_state: State) -> tuple[str, list[str]]:
        commands = [f'/op drop:{p}:{s}' for g in private_state['chain'] for s, p in g['layout'].items()]
        return private_state['reference_answer'], [*commands, '/answer done']

    def debug_details(self, private_state: State) -> list[str]:
        return [f'Врата {i + 1} «{GATES[i][0]}»: {_format(g["layout"])}'
                for i, g in enumerate(private_state['chain'])]


PLUGIN = BeaconGeometryPlugin()
