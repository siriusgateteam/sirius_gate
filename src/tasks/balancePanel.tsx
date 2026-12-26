import { invalidResponse } from "../api/errors";
import {
  isRecord,
  readNumber,
  readString,
  type UnknownRecord,
} from "../api/parsing";
import type { PublicStateBase, TaskKind } from "./kind";
import {
  MACHINE_RESPONSE_HINT,
  machineBehaviour,
  parseMachineOperations,
  type MachineOperation,
} from "./shared/machine";
import "./balancePanel.css";

export type BalanceSubKind = "smoothie_mix" | "mobile_balance";

export type SmoothiePitcher = {
  id: string;
  label: string;
  mix: number[];
};

export type MobileBeam = {
  id: string;
  label: string;
  halfSpan: number;
  parentBeam: string | null;
  hookPos: number | null;
};

export type MobileFixedWeight = {
  beam: string;
  pos: number;
  mass: number;
};

export type MobileMovableWeight = {
  id: string;
  label: string;
  beam: string;
  mass: number;
};

export type SmoothiePublicState = {
  kind: "balance_panel";
  subKind: "smoothie_mix";
  prompt: string;
  responseHint: string;
  ops: MachineOperation[];
  unavailableOps: string[];
  fruits: string[];
  pitchers: SmoothiePitcher[];
  portions: number[];
  currentMix: number[] | null;
  targetMix: number[];
  stepsSoftCap: number;
  stepsTaken: number;
};

export type MobilePublicState = {
  kind: "balance_panel";
  subKind: "mobile_balance";
  prompt: string;
  responseHint: string;
  ops: MachineOperation[];
  unavailableOps: string[];
  beams: MobileBeam[];
  fixedWeights: MobileFixedWeight[];
  movableWeights: MobileMovableWeight[];
  positions: number[];
  torques: number[];
  stepsSoftCap: number;
  stepsTaken: number;
};

export type BalancePanelPublicState = SmoothiePublicState | MobilePublicState;

function readIntArray(value: unknown): number[] | null {
  if (!Array.isArray(value) || !value.every((v) => Number.isInteger(v))) {
    return null;
  }
  return [...value] as number[];
}

function readNumArray(value: unknown): number[] | null {
  if (
    !Array.isArray(value) ||
    !value.every((v) => typeof v === "number" && Number.isFinite(v))
  ) {
    return null;
  }
  return [...value] as number[];
}

function parseSmoothieState(
  state: UnknownRecord,
  base: PublicStateBase,
  ops: MachineOperation[],
  stepsSoftCap: number,
  stepsTaken: number,
): SmoothiePublicState {
  const fruitsRaw = state.fruits;
  const pitchersRaw = state.pitchers;
  const current = isRecord(state.current) ? state.current : null;
  const target = isRecord(state.target) ? state.target : null;

  const fruits =
    Array.isArray(fruitsRaw) && fruitsRaw.every((f) => typeof f === "string")
      ? (fruitsRaw as string[])
      : null;
  const portions = state.model === "coupled" ? [] : current ? readIntArray(current.portions) : null;
  const targetMix = target ? readNumArray(target.mix) : null;

  const pitchers = state.model === "coupled" ? [] : Array.isArray(pitchersRaw)
    ? pitchersRaw.flatMap((item): SmoothiePitcher[] => {
        if (!isRecord(item)) return [];
        const id = readString(item, "id");
        const label = readString(item, "label");
        const mix = readIntArray(item.mix);
        if (!id || !label || !mix) return [];
        return [{ id, label, mix }];
      })
    : null;

  const currentMixRaw = state.currentMix ?? state.current_mix;
  const currentMix =
    currentMixRaw === null || currentMixRaw === undefined
      ? null
      : readNumArray(currentMixRaw);

  if (
    !fruits ||
    !pitchers ||
    !portions ||
    portions.length !== pitchers.length ||
    !targetMix ||
    targetMix.length !== fruits.length
  ) {
    throw invalidResponse("Сервер вернул некорректное состояние задачи «Смузи».", state);
  }

  return {
    kind: "balance_panel",
    subKind: "smoothie_mix",
    ...base,
    ops,
    unavailableOps: Array.isArray(state.unavailable_ops)
      ? state.unavailable_ops.filter((value): value is string => typeof value === "string")
      : [],
    fruits,
    pitchers,
    portions,
    currentMix,
    targetMix,
    stepsSoftCap,
    stepsTaken,
  };
}

function parseMobileState(
  state: UnknownRecord,
  base: PublicStateBase,
  ops: MachineOperation[],
  stepsSoftCap: number,
  stepsTaken: number,
): MobilePublicState {
  const beamsRaw = state.beams;
  const fixedRaw = state.fixedWeights ?? state.fixed_weights;
  const movableRaw = state.movableWeights ?? state.movable_weights;
  const current = isRecord(state.current) ? state.current : null;
  const positions = current ? readIntArray(current.positions) : null;
  const torques = readIntArray(state.torques);

  const beams = Array.isArray(beamsRaw)
    ? beamsRaw.flatMap((item): MobileBeam[] => {
        if (!isRecord(item)) return [];
        const id = readString(item, "id");
        const label = readString(item, "label");
        const halfSpan = readNumber(item, "halfSpan", "half_span");
        const parentBeam = readString(item, "parentBeam", "parent_beam") ?? null;
        const hookPos = readNumber(item, "hookPos", "hook_pos") ?? null;
        if (!id || !label || halfSpan === undefined) return [];
        return [{ id, label, halfSpan, parentBeam, hookPos }];
      })
    : null;

  const fixedWeights = Array.isArray(fixedRaw)
    ? fixedRaw.flatMap((item): MobileFixedWeight[] => {
        if (!isRecord(item)) return [];
        const beam = readString(item, "beam");
        const pos = readNumber(item, "pos");
        const mass = readNumber(item, "mass");
        if (!beam || pos === undefined || mass === undefined) return [];
        return [{ beam, pos, mass }];
      })
    : null;

  const movableWeights = Array.isArray(movableRaw)
    ? movableRaw.flatMap((item): MobileMovableWeight[] => {
        if (!isRecord(item)) return [];
        const id = readString(item, "id");
        const label = readString(item, "label");
        const beam = readString(item, "beam");
        const mass = readNumber(item, "mass");
        if (!id || !label || !beam || mass === undefined) return [];
        return [{ id, label, beam, mass }];
      })
    : null;

  if (
    !beams ||
    beams.length === 0 ||
    !fixedWeights ||
    !movableWeights ||
    !positions ||
    positions.length !== movableWeights.length ||
    !torques ||
    torques.length !== beams.length
  ) {
    throw invalidResponse("Сервер вернул некорректное состояние задачи «Мобиль».", state);
  }

  return {
    kind: "balance_panel",
    subKind: "mobile_balance",
    ...base,
    ops,
    unavailableOps: Array.isArray(state.unavailable_ops)
      ? state.unavailable_ops.filter((value): value is string => typeof value === "string")
      : [],
    beams,
    fixedWeights,
    movableWeights,
    positions,
    torques,
    stepsSoftCap,
    stepsTaken,
  };
}

function parseBalancePanelState(
  state: UnknownRecord,
  base: PublicStateBase,
): BalancePanelPublicState {
  const subKind = readString(state, "subKind", "sub_kind");
  const ops = parseMachineOperations(state.ops);
  const stepsSoftCap = readNumber(state, "stepsSoftCap", "steps_soft_cap") ?? 24;
  const stepsTaken = readNumber(state, "stepsTaken", "steps_taken") ?? 0;

  if (!ops) {
    throw invalidResponse("Сервер не вернул список операций.", state);
  }
  if (subKind === "smoothie_mix") {
    return parseSmoothieState(state, base, ops, stepsSoftCap, stepsTaken);
  }
  if (subKind === "mobile_balance") {
    return parseMobileState(state, base, ops, stepsSoftCap, stepsTaken);
  }
  throw invalidResponse("Неизвестный подвид balance_panel.", state);
}

function MixBar({ fruits, mix }: { fruits: string[]; mix: number[] | null }) {
  if (!mix) {
    return <div className="balance-bar balance-bar--empty">Стакан пуст</div>;
  }
  return (
    <>
      <div className="balance-bar" aria-label="Состав смузи">
        {mix.map((pct, index) => (
          <div
            key={fruits[index]}
            className={`balance-bar__seg balance-bar__seg--${index % 3}`}
            style={{ width: `${Math.max(0, pct)}%` }}
            title={`${fruits[index]}: ${pct}%`}
          />
        ))}
      </div>
      <ul className="balance-legend">
        {fruits.map((fruit, index) => (
          <li key={fruit}>
            <i className={`balance-bar__seg--${index % 3}`} aria-hidden="true" />
            <span>{fruit}:</span>
            <strong>{mix[index]}%</strong>
          </li>
        ))}
      </ul>
    </>
  );
}

function SmoothieScene({ state }: { state: SmoothiePublicState }) {
  return (
    <>
      <div className="balance-smoothie__grid">
        <section className="balance-card balance-card--current">
          <div className="balance-card__title">
            <span>Сейчас в стакане</span>
          </div>
          <MixBar fruits={state.fruits} mix={state.currentMix} />
        </section>

        <section className="balance-card">
          <div className="balance-card__title">
            <span>Цель (рецепт)</span>
          </div>
          <MixBar fruits={state.fruits} mix={state.targetMix} />
        </section>
      </div>

      {state.pitchers.length > 0 && <div className="balance-pitchers" aria-label="Кувшины">
        {state.pitchers.map((pitcher, index) => (
          <div className="balance-pitcher" key={pitcher.id}>
            <div className="balance-pitcher__head">
              <span>{pitcher.label}</span>
              <span className="balance-pitcher__count">
                налито: {state.portions[index]}
              </span>
            </div>
            <MixBar fruits={state.fruits} mix={pitcher.mix} />
          </div>
        ))}
      </div>}
    </>
  );
}

function clampAngle(torque: number): number {
  if (torque === 0) return 0;
  const raw = Math.sign(torque) * Math.min(16, 3 + Math.abs(torque) * 1.4);
  return raw;
}

function MobileSvgScene({ state }: { state: MobilePublicState }) {
  const hasChild = state.beams.length > 1;
  const svgWidth = 600;
  const svgHeight = hasChild ? 330 : 195;

  const topBeam = state.beams[0];
  const childBeam = hasChild ? state.beams[1] : null;
  const topTorque = state.torques[0];
  const childTorque = hasChild ? state.torques[1] : 0;

  const topAngleDeg = clampAngle(topTorque);
  const childAngleDeg = clampAngle(childTorque);
  const topRad = (topAngleDeg * Math.PI) / 180;
  const childRad = (childAngleDeg * Math.PI) / 180;

  const topPivot = { x: svgWidth / 2, y: 52 };
  const topStepPx = topBeam.halfSpan >= 4 ? 58 : 72;
  const childStepPx = 56;

  function pointOnBeam(
    pivot: { x: number; y: number },
    rad: number,
    slot: number,
    stepPx: number,
  ) {
    const dx = slot * stepPx;
    return {
      x: pivot.x + dx * Math.cos(rad),
      y: pivot.y + dx * Math.sin(rad),
    };
  }

  const childHookPoint =
    childBeam && childBeam.hookPos !== null
      ? pointOnBeam(topPivot, topRad, childBeam.hookPos, topStepPx)
      : null;
  const childPivot = childHookPoint
    ? { x: childHookPoint.x, y: childHookPoint.y + 135 }
    : null;

  function renderBeam(
    beam: MobileBeam,
    pivot: { x: number; y: number },
    rad: number,
    stepPx: number,
    torque: number,
  ) {
    const leftEnd = pointOnBeam(pivot, rad, -beam.halfSpan, stepPx);
    const rightEnd = pointOnBeam(pivot, rad, beam.halfSpan, stepPx);
    const slots = Array.from(
      { length: beam.halfSpan * 2 + 1 },
      (_, idx) => idx - beam.halfSpan,
    );

    const slotCounts = new Map<number, number>();
    const nextStackOffset = (slot: number) => {
      const count = slotCounts.get(slot) ?? 0;
      slotCounts.set(slot, count + 1);
      return 34 + count * 34;
    };

    const beamFixed = state.fixedWeights.filter((w) => w.beam === beam.id);
    const beamMovable = state.movableWeights
      .map((w, index) => ({ weight: w, pos: state.positions[index] }))
      .filter(({ weight }) => weight.beam === beam.id);

    const balanced = torque === 0;

    return (
      <g key={beam.id}>
        <line
          x1={leftEnd.x}
          y1={leftEnd.y}
          x2={rightEnd.x}
          y2={rightEnd.y}
          stroke={balanced ? "#1c8a71" : "#354b52"}
          strokeWidth={5}
          strokeLinecap="round"
        />

        {slots.map((slot) => {
          const p = pointOnBeam(pivot, rad, slot, stepPx);
          return (
            <g key={`${beam.id}-slot-${slot}`}>
              <circle
                cx={p.x}
                cy={p.y}
                r={slot === 0 ? 5.5 : 3}
                fill={slot === 0 ? (balanced ? "#1c8a71" : "#006b80") : "#fff"}
                stroke={slot === 0 ? "#fff" : "#5a6d72"}
                strokeWidth={1.5}
              />
              <text
                x={p.x}
                y={p.y - 11}
                textAnchor="middle"
                fontSize={10}
                fontFamily="monospace"
                fill="#5e6d70"
              >
                {slot > 0 ? `+${slot}` : `${slot}`}
              </text>
            </g>
          );
        })}

        {beamFixed.map((weight, idx) => {
          const anchor = pointOnBeam(pivot, rad, weight.pos, stepPx);
          const drop = nextStackOffset(weight.pos);
          const cy = anchor.y + drop;
          return (
            <g key={`${beam.id}-fix-${idx}`}>
              <line
                x1={anchor.x}
                y1={anchor.y}
                x2={anchor.x}
                y2={cy - 13}
                stroke="#6b7a7d"
                strokeWidth={1.5}
              />
              <rect
                x={anchor.x - 20}
                y={cy - 13}
                width={40}
                height={26}
                rx={4}
                fill="#3a4c52"
                stroke="#223035"
                strokeWidth={1.2}
              />
              <text
                x={anchor.x}
                y={cy + 4}
                textAnchor="middle"
                fontSize={11}
                fontWeight={700}
                fontFamily="monospace"
                fill="#fff"
              >
                {weight.mass}кг
              </text>
            </g>
          );
        })}

        {beamMovable.map(({ weight, pos }) => {
          const anchor = pointOnBeam(pivot, rad, pos, stepPx);
          const drop = nextStackOffset(pos);
          const cy = anchor.y + drop;
          return (
            <g key={weight.id}>
              <line
                x1={anchor.x}
                y1={anchor.y}
                x2={anchor.x}
                y2={cy - 14}
                stroke="#006b80"
                strokeWidth={1.8}
              />
              <rect
                x={anchor.x - 23}
                y={cy - 14}
                width={46}
                height={28}
                rx={14}
                fill="#e2f5f8"
                stroke="#006b80"
                strokeWidth={1.8}
              />
              <text
                x={anchor.x}
                y={cy + 4}
                textAnchor="middle"
                fontSize={11}
                fontWeight={700}
                fontFamily="monospace"
                fill="#005263"
              >
                {weight.label}:{weight.mass}
              </text>
            </g>
          );
        })}
      </g>
    );
  }

  return (
    <section className="balance-mobile__stage" aria-label="Подвесной мобиль">
      <div className="balance-mobile__header">
        <span className="balance-card__title" style={{ marginBottom: 0 }}>
          Сейчас (цель — все перекладины на 0)
        </span>
        <div className="balance-mobile__status">
          {state.beams.map((beam, index) => {
            const torque = state.torques[index];
            const balanced = torque === 0;
            const text = balanced
              ? `${beam.label}: равновесие`
              : `${beam.label}: перевес ${torque < 0 ? "влево" : "вправо"}`;
            return (
              <span
                key={beam.id}
                className={`balance-mobile__pill${balanced ? " balance-mobile__pill--ok" : ""}`}
              >
                {text}
              </span>
            );
          })}
        </div>
      </div>

      <svg
        className="balance-mobile__svg"
        viewBox={`0 0 ${svgWidth} ${svgHeight}`}
        role="img"
        aria-label="Схема подвесного мобиля"
      >
        {/* Потолочный подвес верхней перекладины */}
        <line
          x1={topPivot.x - 22}
          y1={12}
          x2={topPivot.x + 22}
          y2={12}
          stroke="#728286"
          strokeWidth={3}
          strokeLinecap="round"
        />
        <line
          x1={topPivot.x}
          y1={12}
          x2={topPivot.x}
          y2={topPivot.y}
          stroke="#728286"
          strokeWidth={2}
        />

        {/* Подвес нижней перекладины к верхней */}
        {childHookPoint && childPivot && (
          <line
            x1={childHookPoint.x}
            y1={childHookPoint.y}
            x2={childPivot.x}
            y2={childPivot.y}
            stroke="#5a6d72"
            strokeWidth={2}
            strokeDasharray="4 3"
          />
        )}

        {renderBeam(topBeam, topPivot, topRad, topStepPx, topTorque)}
        {childBeam &&
          childPivot &&
          renderBeam(childBeam, childPivot, childRad, childStepPx, childTorque)}
      </svg>

      <div className="balance-mobile__legend">
        <span>Тёмные прямоугольники — закреплённые грузы.</span>
        <span>Светлые овалы (A, B…) — подвижные грузы.</span>
      </div>
    </section>
  );
}

function BalancePanel({
  state,
  canAct,
  onOp,
  onReset,
}: {
  state: BalancePanelPublicState;
  canAct: boolean;
  onOp: (opId: string) => void;
  onReset: () => void;
}) {
  return (
    <figure className="balance-panel" aria-label="Панель задачи на баланс">
      {state.subKind === "smoothie_mix" ? (
        <SmoothieScene state={state} />
      ) : (
        <MobileSvgScene state={state} />
      )}

      <ol className="machine-operations" aria-label="Доступные операции">
        {state.ops.map((operation) => (
          <li key={operation.id}>
            <button
              type="button"
              disabled={!canAct || state.unavailableOps.includes(operation.id)}
              onClick={() => onOp(operation.id)}
            >
              <code>{operation.id}</code>
              <span>{operation.label}</span>
            </button>
          </li>
        ))}
      </ol>

      <button
        type="button"
        className="balance-panel__reset"
        disabled={!canAct}
        onClick={onReset}
      >
        Вернуть в начало
      </button>
    </figure>
  );
}

const baseBehaviour = machineBehaviour();

export const balancePanel: TaskKind<BalancePanelPublicState> = {
  defaultResponseHint: MACHINE_RESPONSE_HINT,
  parse: parseBalancePanelState,
  renderScene: ({ state, canAct, onCommand }) => (
    <BalancePanel
      state={state}
      canAct={canAct}
      onOp={(opId) => onCommand(`/op ${opId}`)}
      onReset={() => onCommand("/reset")}
    />
  ),
  ...baseBehaviour,
  opening: (task, number) => {
    const base = baseBehaviour.opening(task, number);
    return {
      ...base,
      opened:
        task.state.subKind === "smoothie_mix" ? (
          <>Открыта задача {number}. Смешайте нужный рецепт или докажите, что он невыполним.</>
        ) : (
          <>Открыта задача {number}. Выставьте мобиль горизонтально или докажите, что это невозможно.</>
        ),
    };
  },
  metaLines: ({ state }) => [
    `Шагов: ${state.stepsTaken} / ${state.stepsSoftCap}`,
  ],
};