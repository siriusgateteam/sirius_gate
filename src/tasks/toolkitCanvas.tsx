import {
  useRef,
  useState,
  type DragEvent,
  type PointerEvent as ReactPointerEvent,
} from "react";
import { invalidResponse } from "../api/errors";
import {
  isRecord,
  readNumber,
  readString,
  readStringList,
  type UnknownRecord,
} from "../api/parsing";
import {
  TASK_COMMANDS,
  type PublicStateBase,
  type TaskCommand,
  type TaskKind,
} from "./kind";
import { BalanceCards, parseBalanceCards, type BalanceCardsState } from "./balanceCards";
import "./toolkitCanvas.css";

export type ToolkitBounds = {
  minX: number;
  maxX: number;
  minY: number;
  maxY: number;
};

export type ToolkitPointPrimitive = {
  type: "point";
  id: string;
  x: number;
  y: number;
  radius: number;
  fill: string;
  stroke: string;
  strokeWidth: number;
  label?: string;
  draggable: boolean;
  dragId: string;
  dragGroup?: string;
  tooltip?: string;
};

export type ToolkitLinePrimitive = {
  type: "line";
  id: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  stroke: string;
  strokeWidth: number;
  dashed: boolean;
  opacity: number;
  label?: string;
};

export type ToolkitPolygonPrimitive = {
  type: "polygon";
  id: string;
  points: [number, number][];
  fill: string;
  stroke: string;
  strokeWidth: number;
  opacity: number;
  dashed: boolean;
  label?: string;
  draggable: boolean;
  dragId: string;
  dragGroup?: string;
};

export type ToolkitCirclePrimitive = {
  type: "circle";
  id: string;
  cx: number;
  cy: number;
  r: number;
  fill: string;
  stroke: string;
  strokeWidth: number;
  dashed: boolean;
  opacity: number;
  label?: string;
  draggable: boolean;
  dragId: string;
  dragGroup?: string;
};

export type ToolkitEllipsePrimitive = {
  type: "ellipse";
  id: string;
  cx: number;
  cy: number;
  rx: number;
  ry: number;
  rotation: number;
  fill: string;
  stroke: string;
  strokeWidth: number;
  dashed: boolean;
  opacity: number;
  label?: string;
};

export type ToolkitSectorPrimitive = {
  type: "sector";
  id: string;
  cx: number;
  cy: number;
  r: number;
  startAngle: number;
  endAngle: number;
  fill: string;
  stroke: string;
  strokeWidth: number;
  opacity: number;
  label?: string;
};

export type ToolkitArcPrimitive = {
  type: "arc";
  id: string;
  cx: number;
  cy: number;
  r: number;
  startAngle: number;
  endAngle: number;
  stroke: string;
  strokeWidth: number;
  dashed: boolean;
  opacity: number;
  label?: string;
};

export type ToolkitTextPrimitive = {
  type: "text";
  id: string;
  x: number;
  y: number;
  text: string;
  fontSize: number;
  fill: string;
  anchor: "start" | "middle" | "end";
  weight: string;
};

export type ToolkitPrimitive =
  | ToolkitPointPrimitive
  | ToolkitLinePrimitive
  | ToolkitPolygonPrimitive
  | ToolkitCirclePrimitive
  | ToolkitEllipsePrimitive
  | ToolkitSectorPrimitive
  | ToolkitArcPrimitive
  | ToolkitTextPrimitive;

export type ToolkitDropZone = {
  id: string;
  x: number;
  y: number;
  radius: number;
  label: string;
  acceptGroups: string[];
  occupiedBy?: string;
  disabled: boolean;
};

export type ToolkitPaletteItem = {
  id: string;
  label: string;
  subtitle: string;
  badge: string;
  color: string;
  dragGroup: string;
  remaining: number | null;
  disabled: boolean;
};

export type ToolkitCounter = {
  label: string;
  value: string;
  tone: string;
};

export type ToolkitLegendItem = {
  label: string;
  color: string;
  shape: string;
};

export type ToolkitSceneDescriptor = {
  title: string;
  bounds: ToolkitBounds;
  showGrid: boolean;
  gridStep: number;
  primitives: ToolkitPrimitive[];
  dropZones: ToolkitDropZone[];
  palette: ToolkitPaletteItem[];
  counters: ToolkitCounter[];
  legend: ToolkitLegendItem[];
  supportsDragDrop: boolean;
  canSubmit: boolean;
  submitLabel: string;
  submitAnswer: string;
  commands: TaskCommand[];
  instructions: string;
  answerHint: string;
  extraMeta: string[];
};

export type ToolkitPluginMeta = {
  name: string;
  title: string;
  version: string;
  author: string;
  toolkitVersion: string;
};

export type ToolkitCanvasPublicState = {
  kind: "toolkit_canvas";
  prompt: string;
  responseHint: string;
  scene: ToolkitSceneDescriptor;
  pluginMeta?: ToolkitPluginMeta;
  balanceCards?: BalanceCardsState;
  gameWinner?: string;
};

function parsePrimitive(raw: unknown): ToolkitPrimitive | null {
  if (!isRecord(raw)) return null;
  const type = readString(raw, "type");
  const id = readString(raw, "id");
  if (!type || !id) return null;

  switch (type) {
    case "point": {
      const x = readNumber(raw, "x");
      const y = readNumber(raw, "y");
      if (x === undefined || y === undefined) return null;
      return {
        type: "point",
        id,
        x,
        y,
        radius: readNumber(raw, "radius") ?? 0.22,
        fill: readString(raw, "fill") ?? "#004278",
        stroke: readString(raw, "stroke") ?? "#ffffff",
        strokeWidth: readNumber(raw, "strokeWidth", "stroke_width") ?? 0.06,
        label: readString(raw, "label"),
        draggable: raw.draggable === true,
        dragId: readString(raw, "dragId", "drag_id") ?? id,
        dragGroup: readString(raw, "dragGroup", "drag_group"),
        tooltip: readString(raw, "tooltip"),
      };
    }
    case "line": {
      const x1 = readNumber(raw, "x1");
      const y1 = readNumber(raw, "y1");
      const x2 = readNumber(raw, "x2");
      const y2 = readNumber(raw, "y2");
      if (
        x1 === undefined ||
        y1 === undefined ||
        x2 === undefined ||
        y2 === undefined
      ) {
        return null;
      }
      return {
        type: "line",
        id,
        x1,
        y1,
        x2,
        y2,
        stroke: readString(raw, "stroke") ?? "#48304d",
        strokeWidth: readNumber(raw, "strokeWidth", "stroke_width") ?? 0.08,
        dashed: raw.dashed === true,
        opacity: readNumber(raw, "opacity") ?? 1,
        label: readString(raw, "label"),
      };
    }
    case "polygon": {
      if (!Array.isArray(raw.points)) return null;
      const points: [number, number][] = [];
      for (const pair of raw.points) {
        if (
          Array.isArray(pair) &&
          pair.length >= 2 &&
          typeof pair[0] === "number" &&
          typeof pair[1] === "number"
        ) {
          points.push([pair[0], pair[1]]);
        }
      }
      if (points.length < 3) return null;
      return {
        type: "polygon",
        id,
        points,
        fill: readString(raw, "fill") ?? "rgba(75, 190, 207, 0.14)",
        stroke: readString(raw, "stroke") ?? "#004278",
        strokeWidth: readNumber(raw, "strokeWidth", "stroke_width") ?? 0.08,
        opacity: readNumber(raw, "opacity") ?? 1,
        dashed: raw.dashed === true,
        label: readString(raw, "label"),
        draggable: raw.draggable === true,
        dragId: readString(raw, "dragId", "drag_id") ?? id,
        dragGroup: readString(raw, "dragGroup", "drag_group"),
      };
    }
    case "circle": {
      const cx = readNumber(raw, "cx");
      const cy = readNumber(raw, "cy");
      const r = readNumber(raw, "r");
      if (cx === undefined || cy === undefined || r === undefined || r <= 0) {
        return null;
      }
      return {
        type: "circle",
        id,
        cx,
        cy,
        r,
        fill: readString(raw, "fill") ?? "rgba(75, 190, 207, 0.18)",
        stroke: readString(raw, "stroke") ?? "#004278",
        strokeWidth: readNumber(raw, "strokeWidth", "stroke_width") ?? 0.08,
        dashed: raw.dashed === true,
        opacity: readNumber(raw, "opacity") ?? 1,
        label: readString(raw, "label"),
        draggable: raw.draggable === true,
        dragId: readString(raw, "dragId", "drag_id") ?? id,
        dragGroup: readString(raw, "dragGroup", "drag_group"),
      };
    }
    case "ellipse": {
      const cx = readNumber(raw, "cx");
      const cy = readNumber(raw, "cy");
      const rx = readNumber(raw, "rx");
      const ry = readNumber(raw, "ry");
      if (
        cx === undefined ||
        cy === undefined ||
        rx === undefined ||
        ry === undefined ||
        rx <= 0 ||
        ry <= 0
      ) {
        return null;
      }
      return {
        type: "ellipse",
        id,
        cx,
        cy,
        rx,
        ry,
        rotation: readNumber(raw, "rotation") ?? 0,
        fill: readString(raw, "fill") ?? "rgba(229, 133, 123, 0.22)",
        stroke: readString(raw, "stroke") ?? "#c45147",
        strokeWidth: readNumber(raw, "strokeWidth", "stroke_width") ?? 0.08,
        dashed: raw.dashed === true,
        opacity: readNumber(raw, "opacity") ?? 1,
        label: readString(raw, "label"),
      };
    }
    case "sector": {
      const cx = readNumber(raw, "cx");
      const cy = readNumber(raw, "cy");
      const r = readNumber(raw, "r");
      const startAngle = readNumber(raw, "startAngle", "start_angle");
      const endAngle = readNumber(raw, "endAngle", "end_angle");
      if (
        cx === undefined ||
        cy === undefined ||
        r === undefined ||
        r <= 0 ||
        startAngle === undefined ||
        endAngle === undefined
      ) {
        return null;
      }
      return {
        type: "sector",
        id,
        cx,
        cy,
        r,
        startAngle,
        endAngle,
        fill: readString(raw, "fill") ?? "rgba(118, 81, 132, 0.24)",
        stroke: readString(raw, "stroke") ?? "#765184",
        strokeWidth: readNumber(raw, "strokeWidth", "stroke_width") ?? 0.08,
        opacity: readNumber(raw, "opacity") ?? 1,
        label: readString(raw, "label"),
      };
    }
    case "arc": {
      const cx = readNumber(raw, "cx");
      const cy = readNumber(raw, "cy");
      const r = readNumber(raw, "r");
      const startAngle = readNumber(raw, "startAngle", "start_angle");
      const endAngle = readNumber(raw, "endAngle", "end_angle");
      if (
        cx === undefined ||
        cy === undefined ||
        r === undefined ||
        r <= 0 ||
        startAngle === undefined ||
        endAngle === undefined
      ) {
        return null;
      }
      return {
        type: "arc",
        id,
        cx,
        cy,
        r,
        startAngle,
        endAngle,
        stroke: readString(raw, "stroke") ?? "#004278",
        strokeWidth: readNumber(raw, "strokeWidth", "stroke_width") ?? 0.1,
        dashed: raw.dashed === true,
        opacity: readNumber(raw, "opacity") ?? 1,
        label: readString(raw, "label"),
      };
    }
    case "text": {
      const x = readNumber(raw, "x");
      const y = readNumber(raw, "y");
      const text = readString(raw, "text");
      if (x === undefined || y === undefined || text === undefined) return null;
      const anchorRaw = readString(raw, "anchor");
      const anchor =
        anchorRaw === "start" || anchorRaw === "end" ? anchorRaw : "middle";
      return {
        type: "text",
        id,
        x,
        y,
        text,
        fontSize: readNumber(raw, "fontSize", "font_size") ?? 0.42,
        fill: readString(raw, "fill") ?? "#2f1f34",
        anchor,
        weight: readString(raw, "weight") ?? "normal",
      };
    }
    default:
      return null;
  }
}

function parseCommands(value: unknown): TaskCommand[] {
  const allowed = new Set<string>(TASK_COMMANDS);
  return readStringList(value).filter((item): item is TaskCommand =>
    allowed.has(item),
  );
}

function parseToolkitCanvasState(
  state: UnknownRecord,
  base: PublicStateBase,
): ToolkitCanvasPublicState {
  const rawScene = isRecord(state.scene) ? state.scene : null;
  const rawBounds =
    rawScene && isRecord(rawScene.bounds) ? rawScene.bounds : null;
  const minX = rawBounds ? readNumber(rawBounds, "minX", "min_x") : undefined;
  const maxX = rawBounds ? readNumber(rawBounds, "maxX", "max_x") : undefined;
  const minY = rawBounds ? readNumber(rawBounds, "minY", "min_y") : undefined;
  const maxY = rawBounds ? readNumber(rawBounds, "maxY", "max_y") : undefined;
  if (
    !rawScene ||
    minX === undefined ||
    maxX === undefined ||
    minY === undefined ||
    maxY === undefined ||
    maxX <= minX ||
    maxY <= minY ||
    !Array.isArray(rawScene.primitives)
  ) {
    throw invalidResponse(
      "Плагин вернул некорректный дескриптор сцены SiriusGate Toolkit.",
      state,
    );
  }

  const primitives = rawScene.primitives
    .map(parsePrimitive)
    .filter((item): item is ToolkitPrimitive => item !== null);

  const rawDropZones = rawScene.dropZones ?? rawScene.drop_zones;
  const dropZones: ToolkitDropZone[] = Array.isArray(rawDropZones)
    ? rawDropZones.flatMap((item): ToolkitDropZone[] => {
        if (!isRecord(item)) return [];
        const id = readString(item, "id");
        const x = readNumber(item, "x");
        const y = readNumber(item, "y");
        if (!id || x === undefined || y === undefined) return [];
        return [
          {
            id,
            x,
            y,
            radius: readNumber(item, "radius") ?? 0.55,
            label: readString(item, "label") ?? id,
            acceptGroups: readStringList(
              item.acceptGroups ?? item.accept_groups,
            ),
            occupiedBy: readString(item, "occupiedBy", "occupied_by"),
            disabled: item.disabled === true,
          },
        ];
      })
    : [];

  const palette: ToolkitPaletteItem[] = Array.isArray(rawScene.palette)
    ? rawScene.palette.flatMap((item): ToolkitPaletteItem[] => {
        if (!isRecord(item)) return [];
        const id = readString(item, "id");
        const label = readString(item, "label");
        if (!id || !label) return [];
        const rem = readNumber(item, "remaining");
        return [
          {
            id,
            label,
            subtitle: readString(item, "subtitle") ?? "",
            badge: readString(item, "badge") ?? "",
            color: readString(item, "color") ?? "#004278",
            dragGroup: readString(item, "dragGroup", "drag_group") ?? "default",
            remaining: rem ?? null,
            disabled: item.disabled === true,
          },
        ];
      })
    : [];

  const counters: ToolkitCounter[] = Array.isArray(rawScene.counters)
    ? rawScene.counters.flatMap((item): ToolkitCounter[] => {
        if (!isRecord(item)) return [];
        const label = readString(item, "label");
        const value = readString(item, "value");
        if (!label || value === undefined) return [];
        return [{ label, value, tone: readString(item, "tone") ?? "neutral" }];
      })
    : [];

  const legend: ToolkitLegendItem[] = Array.isArray(rawScene.legend)
    ? rawScene.legend.flatMap((item): ToolkitLegendItem[] => {
        if (!isRecord(item)) return [];
        const label = readString(item, "label");
        if (!label) return [];
        return [
          {
            label,
            color: readString(item, "color") ?? "#004278",
            shape: readString(item, "shape") ?? "circle",
          },
        ];
      })
    : [];

  const rawMeta = state.pluginMeta ?? state.plugin_meta;
  const pluginMeta: ToolkitPluginMeta | undefined = isRecord(rawMeta)
    ? {
        name: readString(rawMeta, "name") ?? "",
        title: readString(rawMeta, "title") ?? "",
        version: readString(rawMeta, "version") ?? "",
        author: readString(rawMeta, "author") ?? "",
        toolkitVersion:
          readString(rawMeta, "toolkitVersion", "toolkit_version") ?? "",
      }
    : undefined;

  return {
    kind: "toolkit_canvas",
    ...base,
    scene: {
      title: readString(rawScene, "title") ?? "Интерактивная сцена плагина",
      bounds: { minX, maxX, minY, maxY },
      showGrid: rawScene.showGrid !== false && rawScene.show_grid !== false,
      gridStep: readNumber(rawScene, "gridStep", "grid_step") ?? 1,
      primitives,
      dropZones,
      palette,
      counters,
      legend,
      supportsDragDrop:
        rawScene.supportsDragDrop !== false &&
        rawScene.supports_drag_drop !== false,
      canSubmit: rawScene.canSubmit === true || rawScene.can_submit === true,
      submitLabel:
        readString(rawScene, "submitLabel", "submit_label") ??
        "Отправить расстановку",
      submitAnswer:
        readString(rawScene, "submitAnswer", "submit_answer") ?? "done",
      commands: parseCommands(rawScene.commands),
      instructions: readString(rawScene, "instructions") ?? "",
      answerHint:
        readString(rawScene, "answerHint", "answer_hint") ?? base.responseHint,
      extraMeta: readStringList(rawScene.extraMeta ?? rawScene.extra_meta),
    },
    pluginMeta,
    balanceCards: pluginMeta?.name === "balance_seal" ? parseBalanceCards(state) : undefined,
    gameWinner: pluginMeta?.name === "game_theory" ? readString(state, "winner") : undefined,
  };
}

function polarToSvg(
  cx: number,
  cy: number,
  r: number,
  angleDeg: number,
  flipY: (y: number) => number,
): [number, number] {
  const rad = (angleDeg * Math.PI) / 180;
  const mx = cx + r * Math.cos(rad);
  const my = cy + r * Math.sin(rad);
  return [mx, flipY(my)];
}

function arcPath(
  cx: number,
  cy: number,
  r: number,
  startAngle: number,
  endAngle: number,
  flipY: (y: number) => number,
  closeSector: boolean,
): string {
  let sweep = (endAngle - startAngle) % 360;
  if (sweep <= 0) sweep += 360;
  if (sweep >= 359.99) {
    const [x1, y1] = polarToSvg(cx, cy, r, startAngle, flipY);
    const [x2, y2] = polarToSvg(cx, cy, r, startAngle + 180, flipY);
    return `M ${x1} ${y1} A ${r} ${r} 0 1 0 ${x2} ${y2} A ${r} ${r} 0 1 0 ${x1} ${y1}${closeSector ? " Z" : ""}`;
  }
  const [sx, sy] = polarToSvg(cx, cy, r, startAngle, flipY);
  const [ex, ey] = polarToSvg(cx, cy, r, endAngle, flipY);
  const largeArc = sweep > 180 ? 1 : 0;
  // В перевёрнутой по Y системе SVG обход против часовой стрелки соответствует sweep-flag = 0.
  if (closeSector) {
    return `M ${cx} ${flipY(cy)} L ${sx} ${sy} A ${r} ${r} 0 ${largeArc} 0 ${ex} ${ey} Z`;
  }
  return `M ${sx} ${sy} A ${r} ${r} 0 ${largeArc} 0 ${ex} ${ey}`;
}

type DragSession = {
  source: "palette" | "canvas";
  itemId: string;
  dragGroup?: string;
  label: string;
  x: number;
  y: number;
};

function ToolkitCanvasScene({
  state,
  canAct,
  onCommand,
}: {
  state: ToolkitCanvasPublicState;
  canAct: boolean;
  onCommand: (command: string) => void;
}) {
  const { scene } = state;
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [selectedPaletteId, setSelectedPaletteId] = useState<string | null>(
    () => scene.palette.find((item) => !item.disabled)?.id ?? null,
  );
  const [dragSession, setDragSession] = useState<DragSession | null>(null);
  const [hoverZoneId, setHoverZoneId] = useState<string | null>(null);

  const isGame = state.pluginMeta?.name === "game_theory";
  const gamePoints = scene.primitives.filter((primitive) => primitive.type === "point");
  const minY = isGame && gamePoints.length
    ? Math.min(...gamePoints.map((point) => point.y)) - 0.75
    : scene.bounds.minY;
  const hoverMove = isGame ? scene.dropZones.find((zone) => zone.id === hoverZoneId) : undefined;
  const highlightedCells = new Set(hoverMove?.label.split(" + ") ?? []);
  const width = Math.max(1, scene.bounds.maxX - scene.bounds.minX);
  const height = Math.max(1, scene.bounds.maxY - minY);
  const pad = Math.max(width, height) * 0.08;
  const flipY = (y: number) => scene.bounds.maxY + minY - y;
  const unflipY = (svgY: number) => scene.bounds.maxY + minY - svgY;

  const activePaletteItem =
    scene.palette.find(
      (item) => item.id === selectedPaletteId && !item.disabled,
    ) ??
    scene.palette.find((item) => !item.disabled) ??
    null;

  function clientToMathCoords(
    clientX: number,
    clientY: number,
  ): { x: number; y: number } | null {
    const svg = svgRef.current;
    if (!svg) return null;
    const rect = svg.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;
    const vbMinX = scene.bounds.minX - pad;
    const vbMinY = minY - pad;
    const vbW = width + pad * 2;
    const vbH = height + pad * 2;
    const scale = Math.min(rect.width / vbW, rect.height / vbH);
    const renderedW = vbW * scale;
    const renderedH = vbH * scale;
    const offsetX = rect.left + (rect.width - renderedW) / 2;
    const offsetY = rect.top + (rect.height - renderedH) / 2;
    const svgX = vbMinX + (clientX - offsetX) / scale;
    const svgY = vbMinY + (clientY - offsetY) / scale;
    return { x: svgX, y: unflipY(svgY) };
  }

  function nearestDropZone(
    x: number,
    y: number,
    dragGroup?: string,
  ): ToolkitDropZone | null {
    let best: ToolkitDropZone | null = null;
    let bestDist = Infinity;
    for (const zone of scene.dropZones) {
      if (zone.disabled) continue;
      if (
        dragGroup &&
        zone.acceptGroups.length > 0 &&
        !zone.acceptGroups.includes(dragGroup)
      ) {
        continue;
      }
      const dist = Math.hypot(zone.x - x, zone.y - y);
      const snapRadius = Math.max(zone.radius * 1.6, 0.9);
      if (dist <= snapRadius && dist < bestDist) {
        best = zone;
        bestDist = dist;
      }
    }
    return best;
  }

  function handlePaletteDragStart(
    event: DragEvent<HTMLButtonElement>,
    item: ToolkitPaletteItem,
  ) {
    if (!canAct || item.disabled) {
      event.preventDefault();
      return;
    }
    event.dataTransfer.setData(
      "application/x-sirius-toolkit-item",
      JSON.stringify({
        source: "palette",
        itemId: item.id,
        dragGroup: item.dragGroup,
      }),
    );
    event.dataTransfer.effectAllowed = "copyMove";
    setSelectedPaletteId(item.id);
  }

  function handleCanvasDragOver(event: DragEvent<SVGSVGElement>) {
    if (!canAct || !scene.supportsDragDrop) return;
    event.preventDefault();
    event.dataTransfer.dropEffect = "copy";
    const coords = clientToMathCoords(event.clientX, event.clientY);
    if (!coords) {
      setHoverZoneId(null);
      return;
    }
    const zone = nearestDropZone(coords.x, coords.y);
    setHoverZoneId(zone?.id ?? null);
  }

  function handleCanvasDrop(event: DragEvent<SVGSVGElement>) {
    event.preventDefault();
    setHoverZoneId(null);
    if (!canAct || !scene.supportsDragDrop) return;
    const raw = event.dataTransfer.getData("application/x-sirius-toolkit-item");
    if (!raw) return;
    let parsed: { source?: string; itemId?: string; dragGroup?: string };
    try {
      parsed = JSON.parse(raw) as {
        source?: string;
        itemId?: string;
        dragGroup?: string;
      };
    } catch {
      return;
    }
    const coords = clientToMathCoords(event.clientX, event.clientY);
    if (!coords || !parsed.itemId) return;
    const zone = nearestDropZone(coords.x, coords.y, parsed.dragGroup);
    if (!zone) return;
    onCommand(`/op drop:${parsed.itemId}:${zone.id}`);
  }

  function handlePrimitivePointerDown(
    event: ReactPointerEvent<SVGGElement>,
    dragId: string,
    label: string,
    x: number,
    y: number,
    dragGroup?: string,
  ) {
    if (!canAct || !scene.supportsDragDrop) return;
    event.stopPropagation();
    event.currentTarget.setPointerCapture(event.pointerId);
    setDragSession({
      source: "canvas",
      itemId: dragId,
      dragGroup,
      label,
      x,
      y,
    });
  }

  function handleSvgPointerMove(event: ReactPointerEvent<SVGSVGElement>) {
    if (!dragSession) return;
    const coords = clientToMathCoords(event.clientX, event.clientY);
    if (!coords) return;
    setDragSession((current) =>
      current ? { ...current, x: coords.x, y: coords.y } : null,
    );
    const zone = nearestDropZone(coords.x, coords.y, dragSession.dragGroup);
    setHoverZoneId(zone?.id ?? null);
  }

  function handleSvgPointerUp(event: ReactPointerEvent<SVGSVGElement>) {
    if (!dragSession) return;
    const coords = clientToMathCoords(event.clientX, event.clientY);
    const current = dragSession;
    setDragSession(null);
    setHoverZoneId(null);
    if (!coords || !canAct) return;
    const zone = nearestDropZone(coords.x, coords.y, current.dragGroup);
    if (zone) {
      onCommand(`/op move:${current.itemId}:${zone.id}`);
    } else {
      onCommand(`/op remove:${current.itemId}`);
    }
  }

  const directCommands = !scene.supportsDragDrop && scene.dropZones.length === 0 && scene.commands.includes("op");
  const usesMirrorButtons = state.pluginMeta?.name === "mirror_lab";
  const hasCardActions =
    scene.commands.includes("probe") ||
    (!scene.supportsDragDrop && scene.commands.includes("op"));

  function handleZoneClick(zone: ToolkitDropZone) {
    if (!canAct || zone.disabled) return;
    if (zone.occupiedBy) {
      onCommand(`/op remove:${zone.occupiedBy}`);
      return;
    }
    if (hasCardActions) {
      const eligible = scene.palette.filter(
        (item) => !item.disabled && zone.acceptGroups.includes(item.dragGroup),
      );
      const item =
        eligible.find((candidate) => candidate.id === activePaletteItem?.id) ??
        (eligible.length === 1 ? eligible[0] : undefined);
      if (item) onCommand(`/op drop:${item.id}:${zone.id}`);
    } else if (activePaletteItem) {
      onCommand(`/op drop:${activePaletteItem.id}:${zone.id}`);
    }
  }

  const gridStep = Math.max(0.25, scene.gridStep);
  const verticalGrid: number[] = [];
  for (
    let x = Math.ceil(scene.bounds.minX / gridStep) * gridStep;
    x <= scene.bounds.maxX + 1e-6;
    x += gridStep
  ) {
    verticalGrid.push(Number(x.toFixed(4)));
  }
  const horizontalGrid: number[] = [];
  for (
    let y = Math.ceil(scene.bounds.minY / gridStep) * gridStep;
    y <= scene.bounds.maxY + 1e-6;
    y += gridStep
  ) {
    horizontalGrid.push(Number(y.toFixed(4)));
  }

  return (
    <figure className="toolkit-scene" aria-label={scene.title}>
      {scene.counters.length > 0 && (
        <div className="toolkit-counters">
          {scene.counters.map((counter) => (
            <div
              className={`toolkit-counter toolkit-counter--${counter.tone}`}
              key={counter.label}
            >
              <span className="toolkit-counter__label">{counter.label}</span>
              <strong className="toolkit-counter__value">{counter.value}</strong>
            </div>
          ))}
        </div>
      )}

      <div className={isGame ? "toolkit-workspace toolkit-workspace--game" : directCommands ? "toolkit-workspace toolkit-workspace--commands" : hasCardActions ? "toolkit-workspace toolkit-workspace--probes" : "toolkit-workspace"}>
        {scene.palette.length > 0 && (directCommands || scene.supportsDragDrop || !hasCardActions) && (
          <aside className={directCommands ? "toolkit-palette toolkit-palette--commands" : "toolkit-palette"} aria-label={directCommands ? "Команды" : "Палитра объектов"}>
            <div className="toolkit-palette__title">
              {directCommands ? "Команды" : "Перетащите на узел поля"}
            </div>
            {scene.palette.map((item) => {
              const selected = !directCommands && activePaletteItem?.id === item.id;
              return (
                <button
                  type="button"
                  key={item.id}
                  className={[
                    "toolkit-palette__item",
                    selected ? "is-selected" : "",
                    item.disabled ? "is-disabled" : "",
                  ]
                    .filter(Boolean)
                    .join(" ")}
                  draggable={canAct && scene.supportsDragDrop && !item.disabled}
                  disabled={!canAct || item.disabled}
                  onDragStart={(event) => handlePaletteDragStart(event, item)}
                  onClick={() => directCommands ? onCommand(`/op ${item.id}`) : setSelectedPaletteId(item.id)}
                  aria-label={directCommands ? [item.label, item.subtitle].filter(Boolean).join(" — ") : undefined}
                  aria-pressed={directCommands ? undefined : selected}
                >
                  {!directCommands && <span
                    className="toolkit-palette__swatch"
                    style={{ backgroundColor: item.color }}
                    aria-hidden="true"
                  >
                    {item.badge}
                  </span>}
                  <span className="toolkit-palette__body">
                    <span className={directCommands ? "toolkit-command-square" : "toolkit-palette__name"}>{item.label}</span>
                    {item.subtitle && (
                      <span className="toolkit-palette__sub">
                        {item.subtitle}
                      </span>
                    )}
                    {item.remaining !== null && (
                      <span className="toolkit-palette__rem">
                        Осталось: {item.remaining}
                      </span>
                    )}
                  </span>
                </button>
              );
            })}
            {!directCommands && <p className="toolkit-palette__hint">
              {scene.instructions ||
                "Перетащите объект из палитры на узел поля или нажмите узел для установки/снятия."}
            </p>}
          </aside>
        )}

        <div className="toolkit-canvas-shell">
          {usesMirrorButtons && (
            <div className="toolkit-actions" role="group" aria-label="Управление зеркалами">
              {scene.dropZones.map((zone) => (
                <button
                  key={zone.id}
                  type="button"
                  className="toolkit-btn"
                  disabled={!canAct || zone.disabled}
                  onClick={() => handleZoneClick(zone)}
                >
                  {zone.label}
                </button>
              ))}
            </div>
          )}
          <svg
            ref={svgRef}
            className="toolkit-svg"
            viewBox={`${scene.bounds.minX - pad} ${minY - pad} ${width + pad * 2} ${height + pad * 2}`}
            style={{ aspectRatio: `${width + pad * 2} / ${height + pad * 2}` }}
            role={hasCardActions ? "group" : "img"}
            aria-label={scene.title}
            onDragOver={handleCanvasDragOver}
            onDragLeave={() => setHoverZoneId(null)}
            onDrop={handleCanvasDrop}
            onPointerMove={handleSvgPointerMove}
            onPointerUp={handleSvgPointerUp}
          >
            <rect
              className="toolkit-svg__bg"
              x={scene.bounds.minX}
              y={scene.bounds.minY}
              width={width}
              height={height}
            />

            {scene.showGrid && (
              <g className="toolkit-svg__grid" aria-hidden="true">
                {verticalGrid.map((x) => (
                  <g key={`gx-${x}`}>
                    <line
                      className={x === 0 ? "is-axis" : undefined}
                      x1={x}
                      y1={scene.bounds.minY}
                      x2={x}
                      y2={scene.bounds.maxY}
                    />
                    <text
                      className="toolkit-svg__axis-label"
                      x={x}
                      y={scene.bounds.maxY + pad * 0.48}
                      textAnchor="middle"
                    >
                      {x}
                    </text>
                  </g>
                ))}
                {horizontalGrid.map((y) => (
                  <g key={`gy-${y}`}>
                    <line
                      className={y === 0 ? "is-axis" : undefined}
                      x1={scene.bounds.minX}
                      y1={flipY(y)}
                      x2={scene.bounds.maxX}
                      y2={flipY(y)}
                    />
                    <text
                      className="toolkit-svg__axis-label"
                      x={scene.bounds.minX - pad * 0.35}
                      y={flipY(y)}
                      textAnchor="end"
                      dominantBaseline="central"
                    >
                      {y}
                    </text>
                  </g>
                ))}
              </g>
            )}

            {/* Зоны приёмки drag-and-drop */}
            {!hasCardActions && scene.dropZones.map((zone) => {
              const hovered = hoverZoneId === zone.id;
              return (
                <g
                  key={`dz-${zone.id}`}
                  className={[
                    "toolkit-dropzone",
                    hovered ? "is-hovered" : "",
                    zone.occupiedBy ? "is-occupied" : "",
                    zone.disabled ? "is-disabled" : "",
                  ]
                    .filter(Boolean)
                    .join(" ")}
                  onClick={() => handleZoneClick(zone)}
                >
                  <circle
                    cx={zone.x}
                    cy={flipY(zone.y)}
                    r={zone.radius}
                    className="toolkit-dropzone__ring"
                  />
                </g>
              );
            })}

            {/* Декларативные графические примитивы SiriusGate Toolkit (все 8 типов) */}
            {scene.primitives.map((prim) => {
              switch (prim.type) {
                case "polygon": {
                  const pts = prim.points
                    .map(([px, py]) => `${px},${flipY(py)}`)
                    .join(" ");
                  return (
                    <polygon
                      key={prim.id}
                      points={pts}
                      fill={prim.fill}
                      stroke={prim.stroke}
                      strokeWidth={prim.strokeWidth}
                      strokeDasharray={prim.dashed ? "0.24 0.16" : undefined}
                      opacity={prim.opacity}
                    />
                  );
                }
                case "ellipse": {
                  const cySvg = flipY(prim.cy);
                  return (
                    <ellipse
                      key={prim.id}
                      cx={prim.cx}
                      cy={cySvg}
                      rx={prim.rx}
                      ry={prim.ry}
                      transform={
                        prim.rotation
                          ? `rotate(${-prim.rotation} ${prim.cx} ${cySvg})`
                          : undefined
                      }
                      fill={prim.fill}
                      stroke={prim.stroke}
                      strokeWidth={prim.strokeWidth}
                      strokeDasharray={prim.dashed ? "0.24 0.16" : undefined}
                      opacity={prim.opacity}
                    />
                  );
                }
                case "circle": {
                  const cySvg = flipY(prim.cy);
                  return (
                    <circle
                      key={prim.id}
                      cx={prim.cx}
                      cy={cySvg}
                      r={prim.r}
                      fill={prim.fill}
                      stroke={prim.stroke}
                      strokeWidth={prim.strokeWidth}
                      strokeDasharray={prim.dashed ? "0.22 0.14" : undefined}
                      opacity={prim.opacity}
                      pointerEvents="none"
                    />
                  );
                }
                case "sector": {
                  const d = arcPath(
                    prim.cx,
                    prim.cy,
                    prim.r,
                    prim.startAngle,
                    prim.endAngle,
                    flipY,
                    true,
                  );
                  return (
                    <path
                      key={prim.id}
                      d={d}
                      fill={prim.fill}
                      stroke={prim.stroke}
                      strokeWidth={prim.strokeWidth}
                      opacity={prim.opacity}
                      pointerEvents="none"
                    />
                  );
                }
                case "arc": {
                  const d = arcPath(
                    prim.cx,
                    prim.cy,
                    prim.r,
                    prim.startAngle,
                    prim.endAngle,
                    flipY,
                    false,
                  );
                  return (
                    <path
                      key={prim.id}
                      d={d}
                      fill="none"
                      stroke={prim.stroke}
                      strokeWidth={prim.strokeWidth}
                      strokeDasharray={prim.dashed ? "0.22 0.14" : undefined}
                      opacity={prim.opacity}
                      pointerEvents="none"
                    />
                  );
                }
                case "line": {
                  return (
                    <line
                      key={prim.id}
                      x1={prim.x1}
                      y1={flipY(prim.y1)}
                      x2={prim.x2}
                      y2={flipY(prim.y2)}
                      stroke={prim.stroke}
                      strokeWidth={prim.strokeWidth}
                      strokeDasharray={prim.dashed ? "0.2 0.14" : undefined}
                      opacity={prim.opacity}
                      pointerEvents="none"
                    />
                  );
                }
                case "point": {
                  const cySvg = flipY(prim.y);
                  return (
                    <g
                      key={prim.id}
                      className={
                        prim.draggable && canAct
                          ? "toolkit-primitive--draggable"
                          : undefined
                      }
                      onPointerDown={
                        prim.draggable
                          ? (event) =>
                              handlePrimitivePointerDown(
                                event,
                                prim.dragId,
                                prim.label ?? prim.id,
                                prim.x,
                                prim.y,
                                prim.dragGroup,
                              )
                          : undefined
                      }
                    >
                      <circle
                        cx={prim.x}
                        cy={cySvg}
                        r={prim.radius}
                        fill={prim.tooltip && highlightedCells.has(prim.tooltip) ? "#fde9ad" : prim.fill}
                        stroke={prim.stroke}
                        strokeWidth={prim.tooltip && highlightedCells.has(prim.tooltip) ? 0.11 : prim.strokeWidth}
                      >
                        {prim.tooltip && <title>{prim.tooltip}</title>}
                      </circle>
                      {prim.label && (
                        <text
                          x={prim.x}
                          y={cySvg}
                          textAnchor="middle"
                          dominantBaseline="central"
                          fill="#ffffff"
                          fontSize={Math.max(prim.radius * 0.9, 0.28)}
                          fontWeight="700"
                          pointerEvents="none"
                        >
                          {prim.label}
                        </text>
                      )}
                    </g>
                  );
                }
                case "text": {
                  return (
                    <text
                      key={prim.id}
                      x={prim.x}
                      y={flipY(prim.y)}
                      textAnchor={prim.anchor}
                      dominantBaseline="central"
                      fill={prim.fill}
                      fontSize={prim.fontSize}
                      fontWeight={prim.weight}
                      pointerEvents="none"
                    >
                      {prim.text}
                    </text>
                  );
                }
              }
            })}

            {isGame && scene.dropZones.map((zone) => {
              const endpoints = zone.label.split(" + ").map(
                (label) => gamePoints.find((point) => point.tooltip === label),
              );
              if (endpoints.length !== 2 || !endpoints[0] || !endpoints[1]) return null;
              const [first, second] = endpoints;
              const dx = second.x - first.x;
              const dy = second.y - first.y;
              const length = Math.hypot(dx, dy);
              if (!length) return null;
              const trim = Math.min(0.47 / length, 0.3);
              const segment = {
                x1: first.x + dx * trim,
                x2: second.x - dx * trim,
                y1: flipY(first.y + dy * trim),
                y2: flipY(second.y - dy * trim),
              };
              const enabled = canAct && !zone.disabled;
              return (
                <g key={zone.id} className="toolkit-game-link" role="button"
                  tabIndex={enabled ? 0 : -1} aria-disabled={!enabled}
                  aria-label={`Занять ${zone.label}`}
                  onPointerEnter={() => setHoverZoneId(zone.id)}
                  onPointerLeave={() => setHoverZoneId(null)}
                  onFocus={() => setHoverZoneId(zone.id)}
                  onBlur={() => setHoverZoneId(null)}
                  onClick={() => handleZoneClick(zone)}
                  onKeyDown={(event) => {
                    if (enabled && (event.key === "Enter" || event.key === " ")) {
                      event.preventDefault();
                      handleZoneClick(zone);
                    }
                  }}>
                  <title>{zone.label}</title>
                  <line {...segment} className="toolkit-game-link__target" />
                  <line {...segment} className="toolkit-game-link__line" />
                </g>
              );
            })}

            {hasCardActions && !isGame && !usesMirrorButtons && scene.dropZones.map((zone) => {
              const enabled = canAct && !zone.disabled;
              const y = flipY(zone.y);
              return (
                <g
                  key={zone.id}
                  className={`toolkit-card-action${zone.disabled ? " is-selected" : ""}${hoverZoneId === zone.id ? " is-hovered" : ""}`}
                  role="button"
                  tabIndex={enabled ? 0 : -1}
                  aria-disabled={!enabled}
                  aria-label={`${zone.id.replace(/^(probe|mark)-/, "").split("-")[0]} · ${zone.label}`}
                  onClick={() => handleZoneClick(zone)}
                  onKeyDown={(event) => {
                    if (enabled && (event.key === "Enter" || event.key === " ")) {
                      event.preventDefault();
                      handleZoneClick(zone);
                    }
                  }}
                >
                  <rect x={zone.x - zone.radius} y={y - 0.39} width={zone.radius * 2} height={0.78} rx={0.22} />
                  <text x={zone.x} y={y} textAnchor="middle" dominantBaseline="central" pointerEvents="none">
                    {zone.label}
                  </text>
                </g>
              );
            })}

            {/* Призрак перетаскиваемого объекта на холсте */}
            {dragSession && (
              <g className="toolkit-drag-ghost" pointerEvents="none">
                <circle
                  cx={dragSession.x}
                  cy={flipY(dragSession.y)}
                  r={0.38}
                  fill="rgba(0, 66, 120, 0.72)"
                  stroke="#ffffff"
                  strokeWidth={0.08}
                />
                <text
                  x={dragSession.x}
                  y={flipY(dragSession.y)}
                  textAnchor="middle"
                  dominantBaseline="central"
                  fill="#ffffff"
                  fontSize={0.32}
                  fontWeight="700"
                >
                  {dragSession.label}
                </text>
              </g>
            )}
          </svg>
          {scene.legend.length > 0 && (
            <div className="toolkit-legend" aria-label="Условные обозначения">
              {scene.legend.map((item) => (
                <span className="toolkit-legend__item" key={item.label}>
                  <span
                    className={`toolkit-legend__dot toolkit-legend__dot--${item.shape}`}
                    style={{ backgroundColor: item.color }}
                    aria-hidden="true"
                  />
                  {item.label}
                </span>
              ))}
            </div>
          )}

          {isGame && (
            <section className="toolkit-game-moves" aria-label="Ходы">
              <strong role="status">
                {state.gameWinner === "participant" ? "Вы выиграли" :
                  state.gameWinner === "robot" ? "Вы проиграли" : "Нажмите на сплошную линию"}
              </strong>
              {!state.gameWinner && <small>Пунктир — линия недоступна, потому что одна из клеток уже занята или закрыта.</small>}
              {scene.dropZones.length > 0 && (
                <details>
                  <summary>Список ходов</summary>
                  <div className="toolkit-game-moves__list">
                  {scene.dropZones.map((zone) => (
                    <button key={zone.id} type="button" className="toolkit-btn"
                      aria-label={`Занять ${zone.label}`} aria-disabled={!canAct}
                      onPointerEnter={() => setHoverZoneId(zone.id)}
                      onPointerLeave={() => setHoverZoneId(null)}
                      onFocus={() => setHoverZoneId(zone.id)}
                      onBlur={() => setHoverZoneId(null)}
                      onClick={() => handleZoneClick(zone)}>
                      {zone.label}
                    </button>
                  ))}
                  </div>
                </details>
              )}
            </section>
          )}

          <div className="toolkit-actions">
            {scene.commands.includes("undo") && (
              <button
                type="button"
                className="toolkit-btn"
                disabled={!canAct}
                onClick={() => onCommand("/undo")}
              >
                Отменить шаг
              </button>
            )}
            {scene.commands.includes("reset") && (
              <button
                type="button"
                className="toolkit-btn"
                disabled={!canAct}
                onClick={() => onCommand("/reset")}
              >
                Сбросить поле
              </button>
            )}
            {scene.canSubmit && (
              <button
                type="button"
                className="toolkit-btn toolkit-btn--primary"
                disabled={!canAct}
                onClick={() => onCommand(`/answer ${scene.submitAnswer}`)}
              >
                {scene.submitLabel}
              </button>
            )}
          </div>
        </div>
      </div>
    </figure>
  );
}

export const toolkitCanvas: TaskKind<ToolkitCanvasPublicState> = {
  defaultResponseHint: "/answer done",
  parse: parseToolkitCanvasState,
  renderScene: ({ state, canAct, onCommand }) => (
    state.balanceCards ? (
      <BalanceCards board={state.balanceCards} scene={state.scene} canAct={canAct} onCommand={onCommand} />
    ) : (
      <ToolkitCanvasScene state={state} canAct={canAct} onCommand={onCommand} />
    )
  ),
  commands: ({ state }) => state.scene.commands,
  statement: ({ state }) => ({
    heading: state.pluginMeta?.name === "game_theory" || state.pluginMeta?.name === "modular_clocks"
      ? state.scene.title
      : state.pluginMeta?.title || state.scene.title,
  }),
  answerGuide: ({ state }) =>
    state.scene.commands.includes("probe") ? (
      <>Поставьте метку на каждой контрольной карточке и нажмите «Сдать ответ».</>
    ) : !state.scene.supportsDragDrop ? (
      <>{state.scene.answerHint}</>
    ) : (
      <>
        Соберите решение на интерактивной сцене перетаскиванием (drag-and-drop) и
        отправьте его командой <code>{state.scene.answerHint}</code>.
      </>
    ),
  commandGuide: ({ state }) => {
    const cmds = state.scene.commands;
    if (cmds.length === 0 || (!state.scene.supportsDragDrop && !cmds.includes("probe"))) return null;
    return (
      <>
        Доступные команды:{" "}
        {cmds.includes("probe") ? <code>/test P1</code> : cmds.includes("op") && <code>/op drop:ОБЪЕКТ:УЗЕЛ</code>}{" "}
        {cmds.includes("undo") && <code>/undo</code>}{" "}
        {cmds.includes("reset") && <code>/reset</code>}.
      </>
    );
  },
  metaLines: ({ state }) => {
    const lines = [...state.scene.extraMeta];
    if (state.pluginMeta?.name) {
      lines.push(
        `Плагин: ${state.pluginMeta.name} v${state.pluginMeta.version} (SiriusGate Toolkit ${state.pluginMeta.toolkitVersion})`,
      );
    }
    return lines;
  },
  quickActions: ({ state }) => {
    const actions: {
      label: string;
      ariaLabel: string;
      command: string;
      disabled?: boolean;
    }[] = [];
    if (state.scene.commands.includes("undo")) {
      actions.push({
        label: "Отменить",
        ariaLabel: "Отменить последний ход",
        command: "/undo",
      });
    }
    if (state.scene.commands.includes("reset")) {
      actions.push({
        label: "Сбросить",
        ariaLabel: "Сбросить расстановку",
        command: "/reset",
      });
    }
    if (state.scene.canSubmit && !state.scene.commands.includes("probe")) {
      actions.push({
        label: state.scene.submitLabel,
        ariaLabel: state.scene.submitLabel,
        command: `/answer ${state.scene.submitAnswer}`,
      });
    }
    return actions;
  },
};
