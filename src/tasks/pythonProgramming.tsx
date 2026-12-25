import { useState } from "react";
import { invalidResponse } from "../api/errors";
import { readString, type UnknownRecord } from "../api/parsing";
import type { PublicStateBase, TaskKind } from "./kind";
import "./pythonProgramming.css";

type PythonProgrammingState = PublicStateBase & {
  kind: "python_programming";
  family: "python_programming";
  language: "Python";
  sampleInput: number[];
  sampleOutput: number;
  supportedSyntax: string;
};

function parse(state: UnknownRecord, base: PublicStateBase): PythonProgrammingState {
  const sampleInput = state.sample_input;
  if (
    state.kind !== "python_programming" ||
    state.family !== "python_programming" ||
    state.language !== "Python" ||
    !Array.isArray(sampleInput) ||
    !sampleInput.every((value) => typeof value === "number" && Number.isInteger(value)) ||
    typeof state.sample_output !== "number" ||
    !Number.isInteger(state.sample_output)
  ) {
    throw invalidResponse("Сервер вернул некорректную задачу по Python.", state);
  }
  return {
    kind: "python_programming",
    family: "python_programming",
    language: "Python",
    ...base,
    sampleInput: sampleInput as number[],
    sampleOutput: state.sample_output,
    supportedSyntax: readString(state, "supportedSyntax", "supported_syntax") ?? "",
  };
}

function PythonEditor({ state, canAct, onCommand }: {
  state: PythonProgrammingState;
  canAct: boolean;
  onCommand: (command: string) => void;
}) {
  const [code, setCode] = useState("def solve(numbers):\n    result = 0\n    for number in numbers:\n        # Замените эту строку своим решением\n        result += 0\n    return result");
  return (
    <div className="python-programming">
      <p>Пример: <code>solve({JSON.stringify(state.sampleInput)})</code> → <code>{state.sampleOutput}</code></p>
      <p className="python-programming__syntax">Доступный синтаксис: {state.supportedSyntax}</p>
      <label htmlFor="python-programming-code">Ваш код на Python</label>
      <textarea
        id="python-programming-code"
        value={code}
        onChange={(event) => setCode(event.target.value)}
        spellCheck={false}
        rows={12}
        maxLength={4000}
        disabled={!canAct}
      />
      <button type="button" disabled={!canAct || !code.trim()} onClick={() => onCommand(`/answer ${code}`)}>
        Проверить программу
      </button>
      <p>Для подсказки напишите вопрос ассистенту в чате справа. Он поможет найти следующий шаг.</p>
    </div>
  );
}

export const pythonProgramming: TaskKind<PythonProgrammingState> = {
  parse,
  renderScene: (props) => <PythonEditor {...props} />,
  answerGuide: () => null,
  answerExample: () => "/answer def solve(numbers): ...",
};
