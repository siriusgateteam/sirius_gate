import { isRecord, readNumber, readString, type UnknownRecord } from "../api/parsing";
import type { ToolkitSceneDescriptor } from "./toolkitCanvas";

type BalanceCard = { id: string; weights: number[]; label?: number };

export type BalanceCardsState = {
  examples: BalanceCard[];
  probes: BalanceCard[];
  controls: BalanceCard[];
  choices: Record<string, number>;
  distances: number[];
};

export function parseBalanceCards(state: UnknownRecord): BalanceCardsState | undefined {
  function readCards(value: unknown): BalanceCard[] {
    if (!Array.isArray(value)) return [];
    return value.flatMap((card: unknown) => {
      if (!isRecord(card)) return [];
      const id = readString(card, "id");
      const weights = card.weights;
      if (!id || !Array.isArray(weights) || weights.length !== 4 ||
          !weights.every((weight: unknown) => typeof weight === "number" && Number.isFinite(weight))) {
        return [];
      }
      return [{ id, weights, label: readNumber(card, "label") }];
    });
  }

  const examples = readCards(state.examples);
  const probes = readCards(state.probes);
  const controls = readCards(state.controls);
  if (!examples.length || !probes.length || !controls.length) return undefined;
  const choices: Record<string, number> = {};
  if (isRecord(state.choices)) {
    const rawChoices = state.choices;
    for (const card of controls) {
      const value = rawChoices[card.id];
      if (value === 0 || value === 1) choices[card.id] = value;
    }
  }
  const input = state.distances;
  const distances = Array.isArray(input) && input.length === 4 &&
    input.every((item: unknown) => typeof item === "number" && Number.isFinite(item))
    ? input as number[] : [5, 1, 3, 4];
  return { examples, probes, controls, choices, distances };
}

function Scale({ card, distances }: { card: BalanceCard; distances: number[] }) {
  return (
    <div className="balance-scale" aria-label="Рычажные весы">
      <div className="balance-scale__loads">
        {card.weights.map((weight, i) => <strong key={i}>{weight} кг</strong>)}
      </div>
      <div className="balance-scale__beam" aria-hidden="true" />
      <div className="balance-scale__distances">
        {distances.map((distance) => <span key={distance}>{distance} см</span>)}
      </div>
    </div>
  );
}

export function BalanceCards({
  board,
  scene,
  canAct,
  onCommand,
}: {
  board: BalanceCardsState;
  scene: ToolkitSceneDescriptor;
  canAct: boolean;
  onCommand: (command: string) => void;
}) {
  const count = Object.keys(board.choices).length;
  const remaining = board.probes.filter((card) => card.label === undefined).length;
  const groups = [
    { key: "examples", title: "Примеры с ответами", cards: board.examples },
    { key: "probes", title: "Проверьте гипотезу", cards: board.probes },
    { key: "controls", title: "Отметьте контрольные весы", cards: board.controls },
  ] as const;
  return (
    <div className="balance-field">
      <details className="balance-field__help">
        <summary>Как читать весы</summary>
        <p>Килограммы показывают массу груза, сантиметры — расстояние от груза до опоры.</p>
        <p>Для равновесия сложите произведения массы на расстояние отдельно слева и справа.
          Например, груз в 2 кг на расстоянии 3 см даёт вклад 6 кг·см.</p>
      </details>
      <div className="balance-field__progress" role="status">
        Осталось проб: {remaining} · Отмечено: {count} из {board.controls.length}
      </div>
      {groups.map(({ key, title, cards }) => (
        <section key={key} aria-label={title}>
          <h3>{title}</h3>
          <div className="balance-field__cards">
            {cards.map((card, index) => {
              const name = `${key === "examples" ? "Пример" : key === "probes" ? "Проба" : "Карточка"} ${index + 1}`;
              return (
                <article key={card.id} className={`balance-card balance-card--${card.label === 1 ? "yes" : card.label === 0 ? "no" : "plain"}`}>
                  <div className="balance-card__head">
                    <strong>{name}</strong>
                    {card.label !== undefined && <span>{card.label ? "Печать" : "Отклонено"}</span>}
                  </div>
                  <Scale card={card} distances={board.distances} />
                  {key === "probes" && (
                    <button className="toolkit-btn" type="button" aria-label={`${name} · Сделать пробу`}
                      aria-disabled={!canAct || card.label !== undefined}
                      onClick={() => {
                        if (canAct && card.label === undefined) onCommand(`/test ${card.id}`);
                      }}>
                      {card.label === undefined ? "Сделать пробу" : "Проба проверена"}
                    </button>
                  )}
                  {key === "controls" && (
                    <div className="balance-card__buttons">
                      {[0, 1].map((label) => {
                        const text = label ? "Печать" : "Отклонить";
                        const selected = board.choices[card.id] === label;
                        return (
                          <button key={label} type="button" className="toolkit-btn" aria-pressed={selected}
                            aria-label={`${name} · ${text}`} aria-disabled={!canAct}
                            onClick={() => {
                              if (canAct && !selected) onCommand(`/op drop:mark-${label}:mark-${card.id}-${label}`);
                            }}>
                            {text}
                          </button>
                        );
                      })}
                    </div>
                  )}
                </article>
              );
            })}
          </div>
        </section>
      ))}
      <div className="balance-field__submit">
        <button type="button" className="toolkit-btn toolkit-btn--primary" disabled={!canAct || !scene.canSubmit}
          onClick={() => onCommand(`/answer ${scene.submitAnswer}`)}>
          {scene.submitLabel}
        </button>
        {!scene.canSubmit && <small>Чтобы сдать ответ, выберите метку на каждой карточке.</small>}
      </div>
    </div>
  );
}
