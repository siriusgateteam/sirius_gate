"""Плагин SiriusGate Toolkit: «Оптимальное покрытие маяками» (beacon_geometry).

Предметная область: планиметрия и дискретная геометрическая оптимизация (Тип 3).
Однофайловый подключаемый модуль без обращения к ФС, сети, БД и браузерному коду.
"""

from __future__ import annotations

import math
import random
import re

from sirius_gate_toolkit import (
    TOOLKIT_VERSION,
    AnswerCheckResult,
    ArcPrimitive,
    CirclePrimitive,
    DropZone,
    EllipsePrimitive,
    GeneratedVariant,
    GraphicPrimitive,
    LegendItem,
    LinePrimitive,
    PaletteItem,
    PluginActionResult,
    PluginMeta,
    PointPrimitive,
    PolygonPrimitive,
    SceneBounds,
    SceneCounter,
    SceneDescriptor,
    SectorPrimitive,
    State,
    TaskPlugin,
    TextPrimitive,
    VariantValidation,
)

# Границы координатной плоскости и контур исследуемого полигона.
PLANE_MIN_X = 0.0
PLANE_MAX_X = 10.0
PLANE_MIN_Y = 0.0
PLANE_MAX_Y = 8.0
POLYGON_VERTICES: tuple[tuple[float, float], ...] = (
    (0.6, 1.4),
    (1.4, 0.5),
    (8.6, 0.5),
    (9.4, 1.4),
    (9.4, 6.6),
    (8.6, 7.5),
    (1.4, 7.5),
    (0.6, 6.6),
)

EPS = 1e-6

# Конфигурация уровней сложности (1..5): цели, узлы, макс. число маяков, строгость жадной ловушки.
LEVEL_SPECS: tuple[tuple[int, int, int, int, bool], ...] = (
    # (targets_count, active_sites_count, min_opt_beacons, max_beacons, require_greedy_trap)
    (4, 5, 2, 3, False),
    (5, 6, 2, 3, False),
    (6, 7, 2, 4, False),
    (7, 8, 3, 4, True),
    (8, 9, 3, 4, True),
)

# Типы маяков по уровням: (id, label, shape, radius, start_deg, end_deg, cost, limit, color)
BEACON_CATALOG: tuple[tuple[tuple[str, str, str, float, float, float, int, int, str], ...], ...] = (
    # Уровень 1: круговые маяки двух радиусов
    (
        ('M', 'Малый круговой', 'circle', 2.7, 0.0, 360.0, 3, 3, '#004278'),
        ('L', 'Большой круговой', 'circle', 4.1, 0.0, 360.0, 6, 2, '#765184'),
    ),
    # Уровень 2: круговой и направленный секторный маяк
    (
        ('C', 'Круговой маяк', 'circle', 2.9, 0.0, 360.0, 5, 3, '#004278'),
        ('E', 'Сектор Восток', 'sector', 4.6, -55.0, 65.0, 3, 3, '#4bbecf'),
    ),
    # Уровень 3: круговой и два противоположных секторных маяка
    (
        ('C', 'Круговой маяк', 'circle', 2.7, 0.0, 360.0, 4, 3, '#004278'),
        ('E', 'Сектор Восток', 'sector', 4.6, -50.0, 70.0, 3, 3, '#4bbecf'),
        ('W', 'Сектор Запад', 'sector', 4.6, 110.0, 230.0, 3, 3, '#765184'),
    ),
    # Уровень 4: дорогой круговой + два широких сектора (север / юг)
    (
        ('C', 'Круговой маяк', 'circle', 3.3, 0.0, 360.0, 7, 2, '#004278'),
        ('N', 'Сектор Север', 'sector', 4.8, 15.0, 165.0, 4, 3, '#4bbecf'),
        ('S', 'Сектор Юг', 'sector', 4.8, 195.0, 345.0, 4, 3, '#765184'),
    ),
    # Уровень 5: олимпиадный набор с асимметричными ценами и секторами
    (
        ('C', 'Круговой маяк', 'circle', 3.5, 0.0, 360.0, 8, 2, '#004278'),
        ('E', 'Сектор Восток', 'sector', 5.0, -60.0, 60.0, 4, 3, '#4bbecf'),
        ('N', 'Сектор Север', 'sector', 5.0, 60.0, 180.0, 5, 3, '#765184'),
    ),
)

TEXT_ASSIGNMENT_RE = re.compile(r'^([A-Za-z][A-Za-z0-9]*)\s*[@:=]\s*([A-Za-z]\d+)$')


def _point_in_ellipse(px: float, py: float, ellipse: State) -> bool:
    """Проверить попадание точки (px, py) внутрь повёрнутого эллипса помех."""
    dx = px - float(ellipse['cx'])
    dy = py - float(ellipse['cy'])
    rad = math.radians(-float(ellipse['rotation']))
    cos_a = math.cos(rad)
    sin_a = math.sin(rad)
    rx_local = dx * cos_a - dy * sin_a
    ry_local = dx * sin_a + dy * cos_a
    rx = float(ellipse['rx'])
    ry = float(ellipse['ry'])
    return (rx_local / rx) ** 2 + (ry_local / ry) ** 2 <= 1.0 + EPS


def _angle_in_sector(angle_deg: float, start_deg: float, end_deg: float) -> bool:
    """Проверить принадлежность полярного угла дуге [start_deg, end_deg] (против часовой)."""
    norm_start = start_deg % 360.0
    sweep = (end_deg - start_deg) % 360.0
    if sweep <= EPS:
        return True
    rel = (angle_deg - norm_start) % 360.0
    return rel <= sweep + 1e-4 or rel >= 360.0 - 1e-4


def _beacon_covers_point(site: State, beacon: State, target: State) -> bool:
    """Проверить, покрывает ли маяк из опорного узла заданную контрольную точку."""
    dx = float(target['x']) - float(site['x'])
    dy = float(target['y']) - float(site['y'])
    dist = math.hypot(dx, dy)
    if dist > float(beacon['radius']) + EPS:
        return False
    if beacon['shape'] == 'circle' or dist <= EPS:
        return True
    angle_deg = math.degrees(math.atan2(dy, dx))
    return _angle_in_sector(angle_deg, float(beacon['start_angle']), float(beacon['end_angle']))


def _coverage_mask(site: State, beacon: State, targets: list[State]) -> int:
    """Вычислить битовую маску контрольных точек, покрываемых маяком в узле."""
    mask = 0
    for idx, target in enumerate(targets):
        if _beacon_covers_point(site, beacon, target):
            mask |= 1 << idx
    return mask


def _solve_exact(
    sites: list[State], beacons: list[State], targets: list[State], max_beacons: int
) -> tuple[int | None, list[dict[str, str]], int, int]:
    """Точный решатель методом ветвей и границ с подсчётом числа оптимумов.

    Возвращает кортеж:
    (минимальная_стоимость, эталонная_расстановка, число_оптимальных_решений, число_субоптимальных_покрытий).
    """
    active_sites = [site for site in sites if not site.get('blocked')]
    full_mask = (1 << len(targets)) - 1
    if full_mask == 0 or not active_sites:
        return None, [], 0, 0

    # Для каждого активного узла заранее строим непустые варианты установки маяков.
    site_options: list[list[tuple[int, str, int, int]]] = []
    for site in active_sites:
        opts: list[tuple[int, str, int, int]] = []
        for b_idx, beacon in enumerate(beacons):
            mask = _coverage_mask(site, beacon, targets)
            if mask:
                opts.append((b_idx, str(beacon['id']), int(beacon['cost']), mask))
        opts.sort(key=lambda item: (item[2], -item[3].bit_count()))
        site_options.append(opts)

    # Суффиксные объединения масок для гарантированного отсечения недостижимых ветвей.
    n_sites = len(active_sites)
    suffix_union = [0] * (n_sites + 1)
    for idx in range(n_sites - 1, -1, -1):
        union_here = suffix_union[idx + 1]
        for _b_idx, _bid, _cost, mask in site_options[idx]:
            union_here |= mask
        suffix_union[idx] = union_here

    if suffix_union[0] != full_mask:
        return None, [], 0, 0

    limits = [int(beacon['limit']) for beacon in beacons]
    best_cost: int | None = None
    best_solutions: list[dict[str, str]] = []
    suboptimal_found = 0

    def dfs(
        idx: int, covered: int, used_beacons: int, cost: int, counts: list[int], chosen: list[tuple[str, str]]
    ) -> None:
        nonlocal best_cost, suboptimal_found

        if covered == full_mask:
            solution = {site_id: beacon_id for site_id, beacon_id in chosen}
            if best_cost is None or cost < best_cost:
                if best_cost is not None:
                    suboptimal_found += len(best_solutions)
                best_cost = cost
                best_solutions.clear()
                best_solutions.append(solution)
            elif cost == best_cost:
                if len(best_solutions) < 3:
                    best_solutions.append(solution)
            else:
                suboptimal_found += 1
            return

        if idx >= n_sites or used_beacons >= max_beacons:
            return
        if (covered | suffix_union[idx]) != full_mask:
            return
        if best_cost is not None and cost > best_cost:
            return

        site_id = str(active_sites[idx]['id'])
        for b_idx, beacon_id, b_cost, mask in site_options[idx]:
            if counts[b_idx] >= limits[b_idx]:
                continue
            new_covered = covered | mask
            if new_covered == covered:
                continue
            next_cost = cost + b_cost
            if best_cost is not None and next_cost > best_cost:
                continue
            counts[b_idx] += 1
            chosen.append((site_id, beacon_id))
            dfs(idx + 1, new_covered, used_beacons + 1, next_cost, counts, chosen)
            chosen.pop()
            counts[b_idx] -= 1

        dfs(idx + 1, covered, used_beacons, cost, counts, chosen)

    dfs(0, 0, 0, 0, [0] * len(beacons), [])
    return best_cost, best_solutions, len(best_solutions), suboptimal_found


def _solve_greedy_cost(
    sites: list[State], beacons: list[State], targets: list[State], max_beacons: int
) -> int | None:
    """Наивный жадный алгоритм (максимум новых точек на единицу стоимости) для проверки нетривиальности."""
    active_sites = [site for site in sites if not site.get('blocked')]
    full_mask = (1 << len(targets)) - 1
    covered = 0
    total_cost = 0
    used_sites: set[str] = set()
    used_counts = {str(b['id']): 0 for b in beacons}

    for _ in range(max_beacons):
        if covered == full_mask:
            return total_cost
        best_choice: tuple[float, int, str, str, int] | None = None
        for site in active_sites:
            sid = str(site['id'])
            if sid in used_sites:
                continue
            for beacon in beacons:
                bid = str(beacon['id'])
                if used_counts[bid] >= int(beacon['limit']):
                    continue
                mask = _coverage_mask(site, beacon, targets)
                gain = (mask & ~covered).bit_count()
                if gain <= 0:
                    continue
                ratio = gain / float(beacon['cost'])
                candidate = (ratio, -int(beacon['cost']), sid, bid, mask)
                if best_choice is None or candidate[:2] > best_choice[:2]:
                    best_choice = candidate
        if best_choice is None:
            return None
        _ratio, _neg_cost, sid, bid, mask = best_choice
        cost_val = next(int(b['cost']) for b in beacons if str(b['id']) == bid)
        used_sites.add(sid)
        used_counts[bid] += 1
        covered |= mask
        total_cost += cost_val

    return total_cost if covered == full_mask else None


def _evaluate_placements(
    placements: dict[str, str], sites: list[State], beacons: list[State], targets: list[State]
) -> tuple[list[str], int, list[tuple[str, str]]]:
    """Вычислить список покрытых целей, суммарную стоимость и пары лучей (узел -> цель)."""
    site_by_id = {str(site['id']): site for site in sites}
    beacon_by_id = {str(beacon['id']): beacon for beacon in beacons}
    covered_ids: set[str] = set()
    rays: list[tuple[str, str]] = []
    total_cost = 0

    for site_id, beacon_id in sorted(placements.items()):
        site = site_by_id.get(site_id)
        beacon = beacon_by_id.get(beacon_id)
        if site is None or beacon is None or site.get('blocked'):
            continue
        total_cost += int(beacon['cost'])
        for target in targets:
            if _beacon_covers_point(site, beacon, target):
                tid = str(target['id'])
                covered_ids.add(tid)
                rays.append((site_id, tid))

    return sorted(covered_ids), total_cost, rays


def _format_assignment(placements: dict[str, str]) -> str:
    return ', '.join(f'{beacon_id}@{site_id}' for site_id, beacon_id in sorted(placements.items()))


def _beacon_specs_for_level(difficulty: int) -> list[State]:
    raw_specs = BEACON_CATALOG[difficulty - 1]
    return [
        {
            'id': bid,
            'label': label,
            'shape': shape,
            'radius': radius,
            'start_angle': start_deg,
            'end_angle': end_deg,
            'cost': cost,
            'limit': limit,
            'color': color,
        }
        for bid, label, shape, radius, start_deg, end_deg, cost, limit, color in raw_specs
    ]


def _build_candidate(difficulty: int, rng: random.Random) -> tuple[State, State, str]:
    """Построить один геометрический вариант для заданного уровня сложности с помощью rng ядра."""
    targets_count, active_sites_count, _min_opt, max_beacons, _trap = LEVEL_SPECS[difficulty - 1]
    beacons = _beacon_specs_for_level(difficulty)

    # Эллиптическая зона помех: центр внутри плоскости, наклон на уровнях 3–5.
    ellipse = {
        'cx': float(rng.choice((3, 4, 5, 6, 7))),
        'cy': float(rng.choice((3, 4, 5))),
        'rx': 1.25 if difficulty <= 2 else 1.45,
        'ry': 0.85 if difficulty <= 2 else 1.0,
        'rotation': 0.0 if difficulty <= 2 else float(rng.choice((-25, -15, 15, 25))),
    }

    # Доступные целочисленные координаты внутри полигона.
    grid_points = [(x, y) for x in range(1, 10) for y in range(1, 8) if not ((x in (1, 9)) and (y in (1, 7)))]
    outside_ellipse = [pt for pt in grid_points if not _point_in_ellipse(pt[0], pt[1], ellipse)]
    inside_ellipse = [pt for pt in grid_points if _point_in_ellipse(pt[0], pt[1], ellipse)]

    rng.shuffle(outside_ellipse)
    chosen_sites_coords = sorted(outside_ellipse[:active_sites_count])
    used_set = set(chosen_sites_coords)
    remaining_for_targets = [pt for pt in outside_ellipse[active_sites_count:] if pt not in used_set]
    rng.shuffle(remaining_for_targets)
    chosen_targets_coords = sorted(remaining_for_targets[:targets_count])

    sites: list[State] = []
    for idx, (sx, sy) in enumerate(chosen_sites_coords, start=1):
        sites.append({'id': f'S{idx}', 'x': float(sx), 'y': float(sy), 'blocked': False})

    # Добавляем заблокированный узел в зоне помех для наглядного геометрического ограничения.
    blocked_coord = inside_ellipse[0] if inside_ellipse else (int(ellipse['cx']), int(ellipse['cy']))
    sites.append(
        {
            'id': f'S{len(sites) + 1}',
            'x': float(blocked_coord[0]),
            'y': float(blocked_coord[1]),
            'blocked': True,
        }
    )

    targets = [
        {'id': f'T{idx}', 'x': float(tx), 'y': float(ty)}
        for idx, (tx, ty) in enumerate(chosen_targets_coords, start=1)
    ]

    best_cost, best_solutions, opt_count, subopt_count = _solve_exact(sites, beacons, targets, max_beacons)
    greedy_cost = _solve_greedy_cost(sites, beacons, targets, max_beacons)

    beacon_parts: list[str] = []
    for b in beacons:
        if b['shape'] == 'circle':
            geom = f'круг R={b["radius"]}'
        else:
            geom = f'сектор R={b["radius"]}, углы {int(b["start_angle"])}°..{int(b["end_angle"])}°'
        beacon_parts.append(f'{b["id"]} — {b["label"]} ({geom}, цена {b["cost"]}, лимит {b["limit"]})')
    beacon_desc = '; '.join(beacon_parts)
    prompt = (
        f'Уровень {difficulty}. На координатной плоскости отмечены {len(targets)} контрольные точки '
        f'(T1–T{len(targets)}) и опорные узлы (S1–S{len(sites)}). '
        f'В узел, попавший в эллиптическую зону помех, устанавливать маяки нельзя. '
        f'Доступные маяки: {beacon_desc}. Максимум маяков на поле: {max_beacons}. '
        f'Перетащите маяки на опорные узлы так, чтобы покрыть ВСЕ контрольные точки за минимальную '
        f'суммарную стоимость, затем нажмите «Отправить расстановку» или введите /answer done.'
    )

    public_state: State = {
        'difficulty': difficulty,
        'targets': targets,
        'sites': sites,
        'beacons': beacons,
        'ellipse': ellipse,
        'max_beacons': max_beacons,
        'placements': {},
        'covered_targets': [],
        'total_cost': 0,
        'moves_count': 0,
    }
    optimal_layout = best_solutions[0] if best_solutions else {}
    private_state: State = {
        'difficulty': difficulty,
        'targets': targets,
        'sites': sites,
        'beacons': beacons,
        'ellipse': ellipse,
        'max_beacons': max_beacons,
        'optimal_cost': best_cost,
        'optimal_placements': optimal_layout,
        'optimal_count': opt_count,
        'suboptimal_count': subopt_count,
        'greedy_cost': greedy_cost,
        'reference_answer': _format_assignment(optimal_layout) if optimal_layout else '',
        'history': [],
    }
    return public_state, private_state, prompt


class BeaconGeometryPlugin(TaskPlugin):
    """Однофайловый плагин задачи оптимального геометрического покрытия маяками."""

    meta = PluginMeta(
        name='beacon_geometry',
        title='Оптимальное покрытие маяками',
        version='1.0.0',
        author='Команда ИТ-специалитета Университета «Сириус»',
        description=(
            'Планиметрическая задача оптимизации (Тип 3): расставьте круговые и секторные маяки '
            'перетаскиванием на узлы плоскости, чтобы покрыть все контрольные точки с минимальной '
            'суммарной стоимостью в обход эллиптической зоны помех.'
        ),
        toolkit_version=TOOLKIT_VERSION,
        default_weight=10,
        aliases=('beacons', 'маяки'),
    )

    def generate_variant(self, difficulty: int, rng: random.Random, context: State) -> GeneratedVariant:
        _ = context
        if not 1 <= difficulty <= 5:
            raise ValueError('Уровень сложности должен быть от 1 до 5.')

        fallback_variant: GeneratedVariant | None = None
        for _attempt in range(180):
            public_state, private_state, prompt = _build_candidate(difficulty, rng)
            variant = GeneratedVariant(
                prompt=prompt,
                public_state=public_state,
                private_state=private_state,
                response_hint='/answer done (или перечислите расстановку, напр. C@S1, E@S4)',
            )
            validation = self.validate_variant(variant, difficulty)
            if validation.valid:
                return variant
            if private_state['optimal_count'] == 1 and private_state['optimal_cost'] is not None:
                fallback_variant = variant

        if fallback_variant is not None:
            return fallback_variant
        raise RuntimeError(f'Не удалось сгенерировать однозначный вариант для уровня {difficulty}.')

    def validate_variant(self, variant: GeneratedVariant, difficulty: int) -> VariantValidation:
        """Проверить существование, нетривиальность и единственность оптимального решения."""
        if not 1 <= difficulty <= 5:
            return VariantValidation(False, 'invalid_difficulty')
        _t_cnt, _s_cnt, min_opt_beacons, max_beacons, require_trap = LEVEL_SPECS[difficulty - 1]
        priv = variant.private_state
        pub = variant.public_state

        opt_cost = priv.get('optimal_cost')
        opt_count = int(priv.get('optimal_count') or 0)
        opt_placements = priv.get('optimal_placements') or {}
        if opt_cost is None or not opt_placements:
            return VariantValidation(False, 'no_solution')
        if opt_count != 1:
            return VariantValidation(False, f'non_unique_optimum:{opt_count}')
        if len(opt_placements) < min_opt_beacons or len(opt_placements) > max_beacons:
            return VariantValidation(False, 'trivial_or_exceeds_budget')

        # На уровнях 2+ требуем наличия хотя бы одного секторного маяка в оптимуме для разнообразия.
        if difficulty >= 2:
            beacons_by_id = {str(b['id']): b for b in pub.get('beacons', [])}
            has_sector = any(
                beacons_by_id.get(bid, {}).get('shape') == 'sector' for bid in opt_placements.values()
            )
            if not has_sector:
                return VariantValidation(False, 'missing_sector_in_optimum')

        # На уровнях 4–5 требуем нетривиальности (жадный алгоритм ошибается или есть субоптимальные покрытия).
        greedy_cost = priv.get('greedy_cost')
        subopt_count = int(priv.get('suboptimal_count') or 0)
        if require_trap and not ((greedy_cost is None or greedy_cost > opt_cost) or subopt_count >= 2):
            return VariantValidation(False, 'too_easy_for_level')

        # Перепроверяем, что эталон действительно покрывает все цели.
        covered, cost, _rays = _evaluate_placements(
            opt_placements, pub['sites'], pub['beacons'], pub['targets']
        )
        if len(covered) != len(pub['targets']) or cost != opt_cost:
            return VariantValidation(False, 'reference_mismatch')

        return VariantValidation(
            True,
            'ok',
            metrics={
                'optimal_cost': opt_cost,
                'optimal_beacons': len(opt_placements),
                'optimal_count': opt_count,
                'greedy_cost': greedy_cost,
            },
        )

    def _parse_text_placements(
        self, answer: str, sites: list[State], beacons: list[State]
    ) -> dict[str, str] | None:
        cleaned = answer.strip()
        if not cleaned:
            return None
        valid_sites = {str(s['id']).upper(): str(s['id']) for s in sites if not s.get('blocked')}
        valid_beacons = {str(b['id']).upper(): str(b['id']) for b in beacons}
        parsed: dict[str, str] = {}
        tokens = [token.strip() for token in re.split(r'[,;\s]+', cleaned) if token.strip()]
        if not tokens:
            return None
        for token in tokens:
            match = TEXT_ASSIGNMENT_RE.match(token)
            if not match:
                return None
            raw_b, raw_s = match.group(1).upper(), match.group(2).upper()
            if raw_b not in valid_beacons or raw_s not in valid_sites:
                return None
            site_id = valid_sites[raw_s]
            if site_id in parsed:
                return None
            parsed[site_id] = valid_beacons[raw_b]
        return parsed

    def check_answer(self, answer: str, private_state: State, public_state: State) -> AnswerCheckResult:
        """Автоматически проверить расстановку участника по точным условиям и минимальной стоимости."""
        cleaned = answer.strip()
        sites = private_state['sites']
        beacons = private_state['beacons']
        targets = private_state['targets']
        max_beacons = int(private_state['max_beacons'])
        optimal_cost = int(private_state['optimal_cost'])

        if cleaned.casefold() in {'done', 'готово', 'готов', 'submit'}:
            placements = dict(public_state.get('placements') or {})
            source_mode = 'scene'
        else:
            parsed = self._parse_text_placements(cleaned, sites, beacons)
            if parsed is None:
                return AnswerCheckResult(
                    correct=False,
                    continuous_score=0.0,
                    feedback=(
                        'Не удалось распознать ответ. Соберите расстановку перетаскиванием и введите '
                        '/answer done, либо укажите пары вида C@S1, E@S4.'
                    ),
                    reason='invalid_format',
                    efficient=False,
                )
            placements = parsed
            source_mode = 'text'

        # Проверка ограничений по числу маяков и лимитам типов.
        if len(placements) > max_beacons:
            return AnswerCheckResult(
                correct=False,
                continuous_score=0.0,
                feedback=f'Превышен лимит маяков: установлено {len(placements)} из {max_beacons}.',
                reason='beacon_limit_exceeded',
                efficient=False,
            )

        counts: dict[str, int] = {}
        limits = {str(b['id']): int(b['limit']) for b in beacons}
        for bid in placements.values():
            counts[bid] = counts.get(bid, 0) + 1
            if counts[bid] > limits.get(bid, 0):
                return AnswerCheckResult(
                    correct=False,
                    continuous_score=0.0,
                    feedback=f'Превышен лимит маяков типа {bid}.',
                    reason='type_limit_exceeded',
                    efficient=False,
                )

        covered, total_cost, _rays = _evaluate_placements(placements, sites, beacons, targets)
        all_covered = len(covered) == len(targets)

        if not all_covered:
            ratio = len(covered) / max(1, len(targets))
            return AnswerCheckResult(
                correct=False,
                continuous_score=round(ratio * 0.3, 3),
                feedback=(
                    f'Покрыто только {len(covered)} из {len(targets)} контрольных точек. '
                    'Для верного решения должны быть покрыты все цели.'
                ),
                reason='incomplete_coverage',
                efficient=False,
                metrics={
                    'covered_count': len(covered),
                    'targets_count': len(targets),
                    'participant_cost': total_cost,
                    'optimal_cost': optimal_cost,
                    'source_mode': source_mode,
                },
            )

        if total_cost == optimal_cost:
            return AnswerCheckResult(
                correct=True,
                continuous_score=1.0,
                feedback=(
                    f'Верно! Все {len(targets)} контрольные точки покрыты за оптимальную '
                    f'минимальную стоимость {total_cost}.'
                ),
                reason='optimal_solution',
                efficient=True,
                metrics={
                    'covered_count': len(covered),
                    'targets_count': len(targets),
                    'participant_cost': total_cost,
                    'optimal_cost': optimal_cost,
                    'cost_ratio': 1.0,
                    'source_mode': source_mode,
                },
            )

        partial = round(min(0.75, (optimal_cost / max(1, total_cost)) * 0.75), 3)
        return AnswerCheckResult(
            correct=False,
            continuous_score=partial,
            feedback=(
                f'Все {len(targets)} контрольные точки покрыты, но суммарная стоимость {total_cost} '
                'не является минимальной. Существует более дешёвая расстановка.'
            ),
            reason='suboptimal_cost',
            efficient=False,
            metrics={
                'covered_count': len(covered),
                'targets_count': len(targets),
                'participant_cost': total_cost,
                'optimal_cost': optimal_cost,
                'cost_ratio': round(total_cost / max(1, optimal_cost), 3),
                'source_mode': source_mode,
            },
        )

    def apply_action(
        self, action_type: str, payload: State, public_state: State, private_state: State
    ) -> PluginActionResult:
        """Обработать drag-and-drop перенос (drop/move/remove), отмену хода (undo) и сброс (reset)."""
        sites = public_state['sites']
        beacons = public_state['beacons']
        targets = public_state['targets']
        max_beacons = int(public_state['max_beacons'])
        placements = dict(public_state.get('placements') or {})
        history = list(private_state.get('history') or [])

        site_by_id = {str(s['id']): s for s in sites}
        beacon_by_id = {str(b['id']): b for b in beacons}

        def _commit(next_placements: dict[str, str], next_history: list[dict[str, str]], msg: str, norm: str):
            covered, total_cost, _rays = _evaluate_placements(next_placements, sites, beacons, targets)
            next_public = {
                **public_state,
                'placements': next_placements,
                'covered_targets': covered,
                'total_cost': total_cost,
                'moves_count': int(public_state.get('moves_count') or 0) + 1,
            }
            next_private = {**private_state, 'history': next_history}
            return PluginActionResult(
                public_state=next_public,
                private_state=next_private,
                accepted=True,
                reason='ok',
                message=msg,
                normalized_input=norm,
            )

        if action_type == 'reset':
            if not placements:
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='already_empty',
                    message='Поле уже пустое.',
                )
            history.append(dict(placements))
            return _commit({}, history, 'Все маяки сняты с поля.', 'reset')

        if action_type == 'undo':
            if not history:
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='nothing_to_undo',
                    message='Нет ходов для отмены.',
                )
            previous = history.pop()
            return _commit(previous, history, 'Последний ход отменён.', 'undo')

        if action_type != 'apply_op':
            return PluginActionResult(
                public_state=public_state,
                private_state=private_state,
                accepted=False,
                reason='action_not_supported',
                message='Используйте перетаскивание маяков, /op, /undo или /reset.',
            )

        op_id = str(payload.get('op_id') or '').strip()
        parts = op_id.split(':')

        if len(parts) == 3 and parts[0].lower() == 'drop':
            beacon_id = parts[1].upper()
            site_id = parts[2].upper()
            beacon = beacon_by_id.get(beacon_id)
            site = site_by_id.get(site_id)
            if beacon is None or site is None:
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='unknown_target',
                    message=f'Неизвестный маяк или узел: {op_id}.',
                )
            if site.get('blocked'):
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='blocked_by_interference',
                    message=f'Узел {site_id} находится в эллиптической зоне помех: установка запрещена.',
                )
            next_placements = dict(placements)
            already_same = next_placements.get(site_id) == beacon_id
            if already_same:
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='no_change',
                    message=f'В узле {site_id} уже установлен маяк {beacon_id}.',
                )
            next_placements[site_id] = beacon_id
            if len(next_placements) > max_beacons:
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='max_beacons_reached',
                    message=f'Нельзя установить больше {max_beacons} маяков одновременно.',
                )
            used_of_type = sum(1 for val in next_placements.values() if val == beacon_id)
            if used_of_type > int(beacon['limit']):
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='beacon_type_exhausted',
                    message=f'Достигнут лимит маяков типа {beacon_id} ({beacon["limit"]}).',
                )
            history.append(dict(placements))
            return _commit(
                next_placements,
                history,
                f'Маяк {beacon_id} ({beacon["label"]}) установлен в узел {site_id}.',
                f'drop:{beacon_id}:{site_id}',
            )

        if len(parts) == 3 and parts[0].lower() == 'move':
            from_site = parts[1].upper()
            to_site = parts[2].upper()
            if from_site not in placements:
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='source_empty',
                    message=f'В узле {from_site} нет маяка для переноса.',
                )
            target_site = site_by_id.get(to_site)
            if target_site is None or target_site.get('blocked'):
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='blocked_target',
                    message=f'Нельзя перенести маяк в узел {to_site} (узел недоступен или в зоне помех).',
                )
            if from_site == to_site:
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='same_site',
                    message=f'Маяк остался в узле {to_site}.',
                )
            beacon_id = placements[from_site]
            next_placements = dict(placements)
            del next_placements[from_site]
            next_placements[to_site] = beacon_id
            history.append(dict(placements))
            return _commit(
                next_placements,
                history,
                f'Маяк {beacon_id} перенесён из узла {from_site} в узел {to_site}.',
                f'move:{from_site}:{to_site}',
            )

        if len(parts) == 2 and parts[0].lower() == 'remove':
            site_id = parts[1].upper()
            if site_id not in placements:
                return PluginActionResult(
                    public_state=public_state,
                    private_state=private_state,
                    accepted=False,
                    reason='site_already_empty',
                    message=f'В узле {site_id} нет установленного маяка.',
                )
            removed_id = placements[site_id]
            next_placements = dict(placements)
            del next_placements[site_id]
            history.append(dict(placements))
            return _commit(
                next_placements, history, f'Маяк {removed_id} снят с узла {site_id}.', f'remove:{site_id}'
            )

        return PluginActionResult(
            public_state=public_state,
            private_state=private_state,
            accepted=False,
            reason='invalid_op_format',
            message='Используйте /op drop:МАЯК:УЗЕЛ, /op move:УЗЕЛ1:УЗЕЛ2 или /op remove:УЗЕЛ.',
        )

    def get_display(self, public_state: State) -> SceneDescriptor:
        """Сформировать декларативный дескриптор сцены с использованием всех 8 графических примитивов."""
        sites = public_state['sites']
        beacons = public_state['beacons']
        targets = public_state['targets']
        ellipse = public_state['ellipse']
        placements: dict[str, str] = dict(public_state.get('placements') or {})
        max_beacons = int(public_state['max_beacons'])

        site_by_id = {str(s['id']): s for s in sites}
        beacon_by_id = {str(b['id']): b for b in beacons}
        target_by_id = {str(t['id']): t for t in targets}
        covered_ids, total_cost, rays = _evaluate_placements(placements, sites, beacons, targets)
        covered_set = set(covered_ids)

        primitives: list[GraphicPrimitive] = [
            # 1. Многоугольник (polygon): рабочая зона полигона.
            PolygonPrimitive(
                id='study-polygon',
                points=POLYGON_VERTICES,
                fill='rgba(75, 190, 207, 0.06)',
                stroke='#8e7c99',
                stroke_width=0.06,
                dashed=True,
                label='Полигон',
            ),
            # 2. Эллипс (ellipse): зона радиопомех.
            EllipsePrimitive(
                id='interference-ellipse',
                cx=float(ellipse['cx']),
                cy=float(ellipse['cy']),
                rx=float(ellipse['rx']),
                ry=float(ellipse['ry']),
                rotation=float(ellipse['rotation']),
                fill='rgba(229, 133, 123, 0.22)',
                stroke='#c45147',
                stroke_width=0.07,
                dashed=True,
                label='Зона помех',
            ),
            # 8. Текст (text): подпись зоны помех.
            TextPrimitive(
                id='interference-label',
                x=float(ellipse['cx']),
                y=float(ellipse['cy']) + float(ellipse['ry']) + 0.34,
                text='Зона помех',
                font_size=0.33,
                fill='#a63e35',
                weight='600',
            ),
        ]

        # 3, 4, 5. Зоны покрытия установленных маяков: окружность (circle), сектор (sector), дуга (arc).
        for site_id, beacon_id in sorted(placements.items()):
            site = site_by_id[site_id]
            beacon = beacon_by_id[beacon_id]
            sx, sy = float(site['x']), float(site['y'])
            radius = float(beacon['radius'])
            color = str(beacon['color'])
            if beacon['shape'] == 'circle':
                primitives.append(
                    CirclePrimitive(
                        id=f'cov-circle-{site_id}',
                        cx=sx,
                        cy=sy,
                        r=radius,
                        fill='rgba(0, 66, 120, 0.14)',
                        stroke=color,
                        stroke_width=0.07,
                        dashed=True,
                    )
                )
                primitives.append(
                    ArcPrimitive(
                        id=f'cov-arc-{site_id}',
                        cx=sx,
                        cy=sy,
                        r=radius,
                        start_angle=25.0,
                        end_angle=155.0,
                        stroke=color,
                        stroke_width=0.11,
                    )
                )
            else:
                start_a = float(beacon['start_angle'])
                end_a = float(beacon['end_angle'])
                primitives.append(
                    SectorPrimitive(
                        id=f'cov-sector-{site_id}',
                        cx=sx,
                        cy=sy,
                        r=radius,
                        start_angle=start_a,
                        end_angle=end_a,
                        fill='rgba(75, 190, 207, 0.22)',
                        stroke=color,
                        stroke_width=0.06,
                    )
                )
                primitives.append(
                    ArcPrimitive(
                        id=f'cov-arc-{site_id}',
                        cx=sx,
                        cy=sy,
                        r=radius,
                        start_angle=start_a,
                        end_angle=end_a,
                        stroke=color,
                        stroke_width=0.11,
                    )
                )

        # Если маяков ещё нет, показываем ориентировочную дугу-легенду у первого узла и сектор-индикатор.
        if not placements and sites:
            ref_site = sites[0]
            primitives.append(
                CirclePrimitive(
                    id='guide-origin-ring',
                    cx=float(ref_site['x']),
                    cy=float(ref_site['y']),
                    r=0.58,
                    fill='rgba(0, 66, 120, 0.05)',
                    stroke='#9d8ca6',
                    stroke_width=0.05,
                    dashed=True,
                )
            )
            primitives.append(
                SectorPrimitive(
                    id='guide-compass-sector',
                    cx=9.05,
                    cy=7.0,
                    r=0.42,
                    start_angle=-30.0,
                    end_angle=90.0,
                    fill='rgba(75, 190, 207, 0.24)',
                    stroke='#4bbecf',
                    stroke_width=0.05,
                )
            )
            primitives.append(
                ArcPrimitive(
                    id='guide-compass-arc',
                    cx=9.05,
                    cy=7.0,
                    r=0.42,
                    start_angle=-30.0,
                    end_angle=90.0,
                    stroke='#004278',
                    stroke_width=0.08,
                )
            )

        # 6. Линии (line): лучи покрытия от маяков к покрытым контрольным точкам (или ось полигона).
        if rays:
            for idx, (site_id, tid) in enumerate(rays):
                site = site_by_id[site_id]
                target = target_by_id[tid]
                primitives.append(
                    LinePrimitive(
                        id=f'ray-{idx}-{site_id}-{tid}',
                        x1=float(site['x']),
                        y1=float(site['y']),
                        x2=float(target['x']),
                        y2=float(target['y']),
                        stroke='#4f9d79',
                        stroke_width=0.06,
                        dashed=True,
                        opacity=0.85,
                    )
                )
        else:
            primitives.append(
                LinePrimitive(
                    id='axis-guide-line',
                    x1=1.0,
                    y1=0.75,
                    x2=9.0,
                    y2=0.75,
                    stroke='#c8bdd0',
                    stroke_width=0.05,
                    dashed=True,
                )
            )

        # 7. Точки (point): контрольные точки и опорные узлы (установленные маяки — draggable!).
        for target in targets:
            tid = str(target['id'])
            is_cov = tid in covered_set
            primitives.append(
                PointPrimitive(
                    id=f'target-{tid}',
                    x=float(target['x']),
                    y=float(target['y']),
                    radius=0.28,
                    fill='#4f9d79' if is_cov else '#e5857b',
                    stroke='#ffffff',
                    stroke_width=0.07,
                    label=tid,
                    tooltip=f'Контрольная точка {tid} ({"покрыта" if is_cov else "не покрыта"})',
                )
            )

        drop_zones: list[DropZone] = []
        for site in sites:
            sid = str(site['id'])
            sx, sy = float(site['x']), float(site['y'])
            blocked = bool(site.get('blocked'))
            installed_id = placements.get(sid)
            drop_zones.append(
                DropZone(
                    id=sid,
                    x=sx,
                    y=sy,
                    radius=0.46,
                    label=sid,
                    accept_groups=('beacon',),
                    occupied_by=sid if installed_id else None,
                    disabled=blocked,
                )
            )
            if installed_id is not None:
                beacon = beacon_by_id[installed_id]
                primitives.append(
                    PointPrimitive(
                        id=f'placed-{sid}',
                        x=sx,
                        y=sy,
                        radius=0.36,
                        fill=str(beacon['color']),
                        stroke='#ffffff',
                        stroke_width=0.08,
                        label=installed_id,
                        draggable=True,
                        drag_id=sid,
                        drag_group='beacon',
                        tooltip=f'Маяк {installed_id} в узле {sid} (перетащите на другой узел или за поле для снятия)',
                    )
                )
            elif blocked:
                primitives.append(
                    PointPrimitive(
                        id=f'site-blocked-{sid}',
                        x=sx,
                        y=sy,
                        radius=0.22,
                        fill='#c45147',
                        stroke='#ffffff',
                        stroke_width=0.05,
                        label='×',
                        tooltip=f'Узел {sid} заблокирован зоной помех',
                    )
                )
            primitives.append(
                TextPrimitive(
                    id=f'site-label-{sid}',
                    x=sx,
                    y=sy - 0.62,
                    text=sid,
                    font_size=0.32,
                    fill='#a63e35' if blocked else '#48304d',
                    weight='600',
                )
            )

        # Палитра перетаскиваемых маяков.
        used_counts: dict[str, int] = {}
        for bid in placements.values():
            used_counts[bid] = used_counts.get(bid, 0) + 1

        palette_items: list[PaletteItem] = []
        for beacon in beacons:
            bid = str(beacon['id'])
            remaining = max(0, int(beacon['limit']) - used_counts.get(bid, 0))
            geom_text = (
                f'Круг R={beacon["radius"]}'
                if beacon['shape'] == 'circle'
                else f'Сектор R={beacon["radius"]} ({int(beacon["start_angle"])}°..{int(beacon["end_angle"])}°)'
            )
            palette_items.append(
                PaletteItem(
                    id=bid,
                    label=f'{beacon["label"]} · цена {beacon["cost"]}',
                    subtitle=geom_text,
                    badge=bid,
                    color=str(beacon['color']),
                    drag_group='beacon',
                    remaining=remaining,
                    disabled=remaining <= 0 or len(placements) >= max_beacons,
                )
            )

        all_covered = len(covered_set) == len(targets)
        counters = (
            SceneCounter(
                label='Покрыто целей',
                value=f'{len(covered_set)} / {len(targets)}',
                tone='success' if all_covered else 'warning',
            ),
            SceneCounter(label='Текущая стоимость', value=str(total_cost), tone='neutral'),
            SceneCounter(label='Маяков на поле', value=f'{len(placements)} / {max_beacons}', tone='neutral'),
            SceneCounter(label='Ходов сделано', value=str(int(public_state.get('moves_count') or 0))),
        )
        legend = (
            LegendItem(label='Непокрытая цель (T)', color='#e5857b', shape='circle'),
            LegendItem(label='Покрытая цель (T)', color='#4f9d79', shape='circle'),
            LegendItem(label='Круговой маяк', color='#004278', shape='circle'),
            LegendItem(label='Секторный маяк', color='#4bbecf', shape='sector'),
            LegendItem(label='Эллиптическая зона помех', color='#c45147', shape='square'),
        )

        return SceneDescriptor(
            title='Оптимальное покрытие маяками',
            bounds=SceneBounds(PLANE_MIN_X, PLANE_MAX_X, PLANE_MIN_Y, PLANE_MAX_Y),
            primitives=tuple(primitives),
            show_grid=True,
            grid_step=1.0,
            drop_zones=tuple(drop_zones),
            palette=tuple(palette_items),
            counters=counters,
            legend=legend,
            supports_drag_drop=True,
            can_submit=all_covered,
            submit_label='Отправить расстановку',
            submit_answer='done',
            commands=('op', 'undo', 'reset', 'done'),
            instructions=(
                'Перетащите маяк из палитры на свободный узел S или перетащите установленный маяк '
                'на другой узел. Чтобы снять маяк, перетащите его за пределы узлов или нажмите на узел.'
            ),
            answer_hint='/answer done',
            extra_meta=(
                f'Уровень сложности: {public_state["difficulty"]} из 5',
                f'Текущая расстановка: {_format_assignment(placements) if placements else "нет маяков"}',
            ),
        )

    def get_model_context(self, public_state: State) -> State:
        """Контекст для языковой модели: только видимые данные без оптимума и скрытого ответа."""
        placements = dict(public_state.get('placements') or {})
        covered = list(public_state.get('covered_targets') or [])
        return {
            'task_type': 'optimal_geometric_coverage',
            'difficulty': public_state['difficulty'],
            'plane_bounds': {
                'min_x': PLANE_MIN_X,
                'max_x': PLANE_MAX_X,
                'min_y': PLANE_MIN_Y,
                'max_y': PLANE_MAX_Y,
            },
            'targets': public_state['targets'],
            'sites': public_state['sites'],
            'beacons': [
                {
                    'id': b['id'],
                    'label': b['label'],
                    'shape': b['shape'],
                    'radius': b['radius'],
                    'start_angle': b['start_angle'],
                    'end_angle': b['end_angle'],
                    'cost': b['cost'],
                    'limit': b['limit'],
                }
                for b in public_state['beacons']
            ],
            'interference_ellipse': public_state['ellipse'],
            'max_beacons': public_state['max_beacons'],
            'current_placements': placements,
            'covered_targets': covered,
            'current_cost': public_state.get('total_cost', 0),
            'moves_count': public_state.get('moves_count', 0),
            'rules_note': (
                'Необходимо покрыть все контрольные точки с минимальной суммарной стоимостью. '
                'В заблокированные узлы в эллиптической зоне помех ставить маяки нельзя.'
            ),
        }

    def reference_answer(self, private_state: State) -> tuple[str, list[str]]:
        opt = dict(private_state.get('optimal_placements') or {})
        commands = [f'/op drop:{bid}:{sid}' for sid, bid in sorted(opt.items())]
        commands.append('/answer done')
        return _format_assignment(opt), commands

    def debug_details(self, private_state: State) -> list[str]:
        return [
            f'Минимальная стоимость (оптимум): {private_state.get("optimal_cost")}',
            f'Число оптимальных решений: {private_state.get("optimal_count")}',
            f'Оценка жадного алгоритма: {private_state.get("greedy_cost")}',
            f'Эталонная расстановка: {private_state.get("reference_answer")}',
        ]


PLUGIN = BeaconGeometryPlugin()
