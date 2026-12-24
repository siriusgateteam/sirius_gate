"""Декларативные графические примитивы и дескриптор сцены SiriusGate Toolkit.

Плагины описывают визуализацию задачи исключительно через эти структуры без
использования HTML, SVG-разметки или браузерного JavaScript.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

ALLOWED_PRIMITIVE_TYPES = frozenset(
    {'point', 'line', 'polygon', 'circle', 'ellipse', 'sector', 'arc', 'text'}
)


def _finite_number(value: object, field_name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f'Поле {field_name!r} должно быть числом.')
    numeric = float(value)
    if not math.isfinite(numeric):
        raise ValueError(f'Поле {field_name!r} должно быть конечным числом.')
    return numeric


def _clean_str(value: object, field_name: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise ValueError(f'Поле {field_name!r} должно быть строкой.')
    if not allow_empty and not value.strip():
        raise ValueError(f'Поле {field_name!r} не может быть пустым.')
    return value


@dataclass(frozen=True)
class SceneBounds:
    min_x: float
    max_x: float
    min_y: float
    max_y: float

    def to_dict(self) -> dict[str, float]:
        min_x = _finite_number(self.min_x, 'min_x')
        max_x = _finite_number(self.max_x, 'max_x')
        min_y = _finite_number(self.min_y, 'min_y')
        max_y = _finite_number(self.max_y, 'max_y')
        if max_x <= min_x or max_y <= min_y:
            raise ValueError('Границы сцены должны удовлетворять max_x > min_x и max_y > min_y.')
        return {'min_x': min_x, 'max_x': max_x, 'min_y': min_y, 'max_y': max_y}


@dataclass(frozen=True)
class PointPrimitive:
    id: str
    x: float
    y: float
    radius: float = 0.22
    fill: str = '#004278'
    stroke: str = '#ffffff'
    stroke_width: float = 0.06
    label: str | None = None
    draggable: bool = False
    drag_id: str | None = None
    drag_group: str | None = None
    tooltip: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            'type': 'point',
            'id': _clean_str(self.id, 'id'),
            'x': _finite_number(self.x, 'x'),
            'y': _finite_number(self.y, 'y'),
            'radius': max(0.02, _finite_number(self.radius, 'radius')),
            'fill': _clean_str(self.fill, 'fill'),
            'stroke': _clean_str(self.stroke, 'stroke'),
            'stroke_width': max(0.0, _finite_number(self.stroke_width, 'stroke_width')),
            'label': self.label,
            'draggable': bool(self.draggable),
            'drag_id': self.drag_id or self.id,
            'drag_group': self.drag_group,
            'tooltip': self.tooltip,
        }


@dataclass(frozen=True)
class LinePrimitive:
    id: str
    x1: float
    y1: float
    x2: float
    y2: float
    stroke: str = '#48304d'
    stroke_width: float = 0.08
    dashed: bool = False
    opacity: float = 1.0
    label: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            'type': 'line',
            'id': _clean_str(self.id, 'id'),
            'x1': _finite_number(self.x1, 'x1'),
            'y1': _finite_number(self.y1, 'y1'),
            'x2': _finite_number(self.x2, 'x2'),
            'y2': _finite_number(self.y2, 'y2'),
            'stroke': _clean_str(self.stroke, 'stroke'),
            'stroke_width': max(0.01, _finite_number(self.stroke_width, 'stroke_width')),
            'dashed': bool(self.dashed),
            'opacity': min(1.0, max(0.0, _finite_number(self.opacity, 'opacity'))),
            'label': self.label,
        }


@dataclass(frozen=True)
class PolygonPrimitive:
    id: str
    points: tuple[tuple[float, float], ...]
    fill: str = 'rgba(75, 190, 207, 0.12)'
    stroke: str = '#004278'
    stroke_width: float = 0.08
    opacity: float = 1.0
    dashed: bool = False
    label: str | None = None
    draggable: bool = False
    drag_id: str | None = None
    drag_group: str | None = None

    def to_dict(self) -> dict[str, Any]:
        if len(self.points) < 3:
            raise ValueError('Многоугольник должен содержать не менее 3 вершин.')
        coords = [
            [_finite_number(px, 'polygon.x'), _finite_number(py, 'polygon.y')] for px, py in self.points
        ]
        return {
            'type': 'polygon',
            'id': _clean_str(self.id, 'id'),
            'points': coords,
            'fill': _clean_str(self.fill, 'fill'),
            'stroke': _clean_str(self.stroke, 'stroke'),
            'stroke_width': max(0.0, _finite_number(self.stroke_width, 'stroke_width')),
            'opacity': min(1.0, max(0.0, _finite_number(self.opacity, 'opacity'))),
            'dashed': bool(self.dashed),
            'label': self.label,
            'draggable': bool(self.draggable),
            'drag_id': self.drag_id or self.id,
            'drag_group': self.drag_group,
        }


@dataclass(frozen=True)
class CirclePrimitive:
    id: str
    cx: float
    cy: float
    r: float
    fill: str = 'rgba(75, 190, 207, 0.18)'
    stroke: str = '#004278'
    stroke_width: float = 0.08
    dashed: bool = False
    opacity: float = 1.0
    label: str | None = None
    draggable: bool = False
    drag_id: str | None = None
    drag_group: str | None = None

    def to_dict(self) -> dict[str, Any]:
        radius = _finite_number(self.r, 'r')
        if radius <= 0:
            raise ValueError('Радиус окружности должен быть строго положительным.')
        return {
            'type': 'circle',
            'id': _clean_str(self.id, 'id'),
            'cx': _finite_number(self.cx, 'cx'),
            'cy': _finite_number(self.cy, 'cy'),
            'r': radius,
            'fill': _clean_str(self.fill, 'fill'),
            'stroke': _clean_str(self.stroke, 'stroke'),
            'stroke_width': max(0.0, _finite_number(self.stroke_width, 'stroke_width')),
            'dashed': bool(self.dashed),
            'opacity': min(1.0, max(0.0, _finite_number(self.opacity, 'opacity'))),
            'label': self.label,
            'draggable': bool(self.draggable),
            'drag_id': self.drag_id or self.id,
            'drag_group': self.drag_group,
        }


@dataclass(frozen=True)
class EllipsePrimitive:
    id: str
    cx: float
    cy: float
    rx: float
    ry: float
    rotation: float = 0.0
    fill: str = 'rgba(229, 133, 123, 0.22)'
    stroke: str = '#c45147'
    stroke_width: float = 0.08
    dashed: bool = True
    opacity: float = 1.0
    label: str | None = None

    def to_dict(self) -> dict[str, Any]:
        rx = _finite_number(self.rx, 'rx')
        ry = _finite_number(self.ry, 'ry')
        if rx <= 0 or ry <= 0:
            raise ValueError('Полуоси эллипса должны быть строго положительными.')
        return {
            'type': 'ellipse',
            'id': _clean_str(self.id, 'id'),
            'cx': _finite_number(self.cx, 'cx'),
            'cy': _finite_number(self.cy, 'cy'),
            'rx': rx,
            'ry': ry,
            'rotation': _finite_number(self.rotation, 'rotation'),
            'fill': _clean_str(self.fill, 'fill'),
            'stroke': _clean_str(self.stroke, 'stroke'),
            'stroke_width': max(0.0, _finite_number(self.stroke_width, 'stroke_width')),
            'dashed': bool(self.dashed),
            'opacity': min(1.0, max(0.0, _finite_number(self.opacity, 'opacity'))),
            'label': self.label,
        }


@dataclass(frozen=True)
class SectorPrimitive:
    """Круговой сектор в математических градусах (0° = вправо, против часовой стрелки)."""

    id: str
    cx: float
    cy: float
    r: float
    start_angle: float
    end_angle: float
    fill: str = 'rgba(118, 81, 132, 0.24)'
    stroke: str = '#765184'
    stroke_width: float = 0.08
    opacity: float = 1.0
    label: str | None = None

    def to_dict(self) -> dict[str, Any]:
        radius = _finite_number(self.r, 'r')
        if radius <= 0:
            raise ValueError('Радиус сектора должен быть строго положительным.')
        return {
            'type': 'sector',
            'id': _clean_str(self.id, 'id'),
            'cx': _finite_number(self.cx, 'cx'),
            'cy': _finite_number(self.cy, 'cy'),
            'r': radius,
            'start_angle': _finite_number(self.start_angle, 'start_angle'),
            'end_angle': _finite_number(self.end_angle, 'end_angle'),
            'fill': _clean_str(self.fill, 'fill'),
            'stroke': _clean_str(self.stroke, 'stroke'),
            'stroke_width': max(0.0, _finite_number(self.stroke_width, 'stroke_width')),
            'opacity': min(1.0, max(0.0, _finite_number(self.opacity, 'opacity'))),
            'label': self.label,
        }


@dataclass(frozen=True)
class ArcPrimitive:
    """Дуга окружности в математических градусах (0° = вправо, против часовой стрелки)."""

    id: str
    cx: float
    cy: float
    r: float
    start_angle: float
    end_angle: float
    stroke: str = '#004278'
    stroke_width: float = 0.1
    dashed: bool = False
    opacity: float = 1.0
    label: str | None = None

    def to_dict(self) -> dict[str, Any]:
        radius = _finite_number(self.r, 'r')
        if radius <= 0:
            raise ValueError('Радиус дуги должен быть строго положительным.')
        return {
            'type': 'arc',
            'id': _clean_str(self.id, 'id'),
            'cx': _finite_number(self.cx, 'cx'),
            'cy': _finite_number(self.cy, 'cy'),
            'r': radius,
            'start_angle': _finite_number(self.start_angle, 'start_angle'),
            'end_angle': _finite_number(self.end_angle, 'end_angle'),
            'stroke': _clean_str(self.stroke, 'stroke'),
            'stroke_width': max(0.01, _finite_number(self.stroke_width, 'stroke_width')),
            'dashed': bool(self.dashed),
            'opacity': min(1.0, max(0.0, _finite_number(self.opacity, 'opacity'))),
            'label': self.label,
        }


@dataclass(frozen=True)
class TextPrimitive:
    id: str
    x: float
    y: float
    text: str
    font_size: float = 0.42
    fill: str = '#2f1f34'
    anchor: str = 'middle'
    weight: str = 'normal'

    def to_dict(self) -> dict[str, Any]:
        if self.anchor not in {'start', 'middle', 'end'}:
            raise ValueError('Поле anchor должно быть start, middle или end.')
        return {
            'type': 'text',
            'id': _clean_str(self.id, 'id'),
            'x': _finite_number(self.x, 'x'),
            'y': _finite_number(self.y, 'y'),
            'text': _clean_str(self.text, 'text', allow_empty=True),
            'font_size': max(0.1, _finite_number(self.font_size, 'font_size')),
            'fill': _clean_str(self.fill, 'fill'),
            'anchor': self.anchor,
            'weight': _clean_str(self.weight, 'weight'),
        }


GraphicPrimitive = (
    PointPrimitive
    | LinePrimitive
    | PolygonPrimitive
    | CirclePrimitive
    | EllipsePrimitive
    | SectorPrimitive
    | ArcPrimitive
    | TextPrimitive
)


@dataclass(frozen=True)
class DropZone:
    """Точка/область приёмки перетаскиваемого объекта на сцене."""

    id: str
    x: float
    y: float
    radius: float = 0.55
    label: str = ''
    accept_groups: tuple[str, ...] = ()
    occupied_by: str | None = None
    disabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            'id': _clean_str(self.id, 'drop_zone.id'),
            'x': _finite_number(self.x, 'drop_zone.x'),
            'y': _finite_number(self.y, 'drop_zone.y'),
            'radius': max(0.1, _finite_number(self.radius, 'drop_zone.radius')),
            'label': self.label,
            'accept_groups': list(self.accept_groups),
            'occupied_by': self.occupied_by,
            'disabled': bool(self.disabled),
        }


@dataclass(frozen=True)
class PaletteItem:
    """Перетаскиваемый элемент палитры (например, тип маяка или фишка)."""

    id: str
    label: str
    subtitle: str
    badge: str
    color: str = '#004278'
    drag_group: str = 'default'
    remaining: int | None = None
    disabled: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            'id': _clean_str(self.id, 'palette_item.id'),
            'label': _clean_str(self.label, 'palette_item.label'),
            'subtitle': self.subtitle,
            'badge': self.badge,
            'color': _clean_str(self.color, 'palette_item.color'),
            'drag_group': _clean_str(self.drag_group, 'palette_item.drag_group'),
            'remaining': self.remaining,
            'disabled': bool(self.disabled),
        }


@dataclass(frozen=True)
class SceneCounter:
    label: str
    value: str
    tone: str = 'neutral'

    def to_dict(self) -> dict[str, str]:
        return {'label': self.label, 'value': self.value, 'tone': self.tone}


@dataclass(frozen=True)
class LegendItem:
    label: str
    color: str
    shape: str = 'circle'

    def to_dict(self) -> dict[str, str]:
        return {'label': self.label, 'color': self.color, 'shape': self.shape}


@dataclass(frozen=True)
class SceneDescriptor:
    """Полное декларативное описание интерактивной сцены плагина."""

    title: str
    bounds: SceneBounds
    primitives: tuple[GraphicPrimitive, ...]
    show_grid: bool = True
    grid_step: float = 1.0
    drop_zones: tuple[DropZone, ...] = ()
    palette: tuple[PaletteItem, ...] = ()
    counters: tuple[SceneCounter, ...] = ()
    legend: tuple[LegendItem, ...] = ()
    supports_drag_drop: bool = True
    can_submit: bool = False
    submit_label: str = 'Отправить расстановку'
    submit_answer: str = 'done'
    commands: tuple[str, ...] = ('op', 'undo', 'reset', 'done')
    instructions: str = ''
    answer_hint: str = '/answer done'
    extra_meta: tuple[str, ...] = field(default_factory=tuple)

    def to_dict(self) -> dict[str, Any]:
        primitives_data = [primitive.to_dict() for primitive in self.primitives]
        for item in primitives_data:
            if item.get('type') not in ALLOWED_PRIMITIVE_TYPES:
                raise ValueError(f'Неподдерживаемый графический примитив: {item.get("type")!r}')
        return {
            'title': _clean_str(self.title, 'title'),
            'bounds': self.bounds.to_dict(),
            'show_grid': bool(self.show_grid),
            'grid_step': max(0.1, _finite_number(self.grid_step, 'grid_step')),
            'primitives': primitives_data,
            'drop_zones': [zone.to_dict() for zone in self.drop_zones],
            'palette': [item.to_dict() for item in self.palette],
            'counters': [counter.to_dict() for counter in self.counters],
            'legend': [item.to_dict() for item in self.legend],
            'supports_drag_drop': bool(self.supports_drag_drop),
            'can_submit': bool(self.can_submit),
            'submit_label': self.submit_label,
            'submit_answer': self.submit_answer,
            'commands': list(self.commands),
            'instructions': self.instructions,
            'answer_hint': self.answer_hint,
            'extra_meta': list(self.extra_meta),
        }
