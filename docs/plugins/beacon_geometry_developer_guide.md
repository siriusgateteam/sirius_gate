# Документация разработчика: SiriusGate Toolkit и плагин `beacon_geometry`

## 1. Архитектура SiriusGate Toolkit (C4 — уровень 3, диаграмма компонентов)

SiriusGate Toolkit расширяет ядро Sirius Gate подключаемым слоем однофайловых Python-плагинов без изменения бизнес-логики встроенных семейств задач и без внедрения браузерного JavaScript со стороны плагина.

```mermaid
flowchart LR
    subgraph Frontend["Веб-клиент (React + TypeScript)"]
        UI["ParticipantWorkspace / TaskSandbox"]
        Canvas["ToolkitCanvas (декларативный SVG-рендерер, 8 примитивов + Drag-and-Drop)"]
        UI --> Canvas
    end

    subgraph Core["Ядро Sirius Gate (FastAPI + SQLAlchemy)"]
        API["REST API (/tasks, /sandbox, /plugins, /assistant)"]
        Bridge["toolkit_bridge.py (PluginManager + адаптер TaskFamily)"]
        Registry["tasks/registry.py (FAMILIES)"]
        Telemetry["events.py / telemetry.py (Журнал ходов)"]
        AI["ai/context.py + ai/service.py (Контекст БЯМ)"]
        API --> Registry
        API --> Bridge
        API --> Telemetry
        API --> AI
        Bridge --> Registry
    end

    subgraph Toolkit["Пакет sirius_gate_toolkit"]
        Contract["contract.py (TaskPlugin, PluginMeta, TOOLKIT_VERSION=1.0)"]
        Primitives["primitives.py (8 графических примитивов, SceneDescriptor)"]
        Validator["validator.py (AST-анализ безопасности + динамическая проверка)"]
        Loader["loader.py (Ограниченные builtins + контроль версии)"]
        Exec["sandbox_exec.py (Детерминированный RNG + таймаут)"]
        Loader --> Validator
        Loader --> Exec
        Validator --> Contract
        Validator --> Primitives
    end

    subgraph Plugins["Каталог однофайловых плагинов (backend/plugins/)"]
        Beacon["beacon_geometry.py (PLUGIN: BeaconGeometryPlugin)"]
    end

    Canvas <-->|"JSON SceneDescriptor / apply_op (drop, move, remove)"| API
    Bridge --> Loader
    Loader -.->|"Безопасная загрузка и валидация"| Beacon
    Beacon --> Contract
    Beacon --> Primitives
```

## 2. Контракт плагина и гарантии платформы

Каждый плагин — это **один самодостаточный `.py`-файл**, определяющий объект `PLUGIN` (экземпляр `TaskPlugin`) с метаданными `PluginMeta`:

- `name` — уникальный ключ семейства (`beacon_geometry`);
- `version` — семантическая версия плагина (`1.0.0`, обязана меняться при изменении правил генерации или проверки);
- `author`, `description` — сведения об авторе и задаче;
- `toolkit_version` — целевая версия платформы (`1.0`). При несовпадении с `TOOLKIT_VERSION` плагин **не подключается**, а платформа возвращает диагностическое сообщение `TOOLKIT_VERSION_MISMATCH`.

### Обязательные методы контракта `TaskPlugin`

1. `generate_variant(difficulty: int, rng: random.Random, context: State) -> GeneratedVariant` — детерминированная генерация варианта для сложности `1..5` исключительно через переданный ядром `rng`.
2. `validate_variant(variant: GeneratedVariant, difficulty: int) -> VariantValidation` — отбраковка некорректных вариантов (нет решения, неединственный оптимум, тривиальность).
3. `check_answer(answer: str, private_state: State, public_state: State) -> AnswerCheckResult` — автоматическая оценка ответа.
4. `get_display(public_state: State) -> SceneDescriptor` — декларативное описание графической сцены.
5. `get_model_context(public_state: State) -> State` — видимый контекст задачи для БЯМ без скрытых параметров.
6. `apply_action(action_type, payload, public_state, private_state) -> PluginActionResult` — обработка ходов участника, включая перетаскивание (`drop:МАЯК:УЗЕЛ`, `move:УЗЕЛ1:УЗЕЛ2`, `remove:УЗЕЛ`), `/undo` и `/reset`.

### Декларативные графические примитивы (все 8 типов из ТЗ)

Пакет `sirius_gate_toolkit.primitives` предоставляет строгие структуры данных, которые фронтенд-компонент `ToolkitCanvas` (`src/tasks/toolkitCanvas.tsx`) отрисовывает в SVG без выполнения стороннего кода:

| № | Примитив | Класс Python | Роль в плагине `beacon_geometry` |
| :-: | :--- | :--- | :--- |
| 1 | Точка | `PointPrimitive` | Контрольные точки `T1..Tm`, заблокированные узлы, перетаскиваемые маяки (`draggable=True`) |
| 2 | Линия | `LinePrimitive` | Лучи покрытия от установленных маяков к покрытым контрольным точкам |
| 3 | Многоугольник | `PolygonPrimitive` | Контур рабочего полигона на плоскости |
| 4 | Окружность | `CirclePrimitive` | Зона покрытия кругового маяка радиуса $R$ |
| 5 | Эллипс | `EllipsePrimitive` | Наклонная запретная зона радиопомех |
| 6 | Сектор | `SectorPrimitive` | Зона покрытия направленного секторного маяка $[\alpha_1, \alpha_2]$ |
| 7 | Дуга | `ArcPrimitive` | Внешняя дуга границы дальности маяка |
| 8 | Текст | `TextPrimitive` | Подписи опорных узлов `S1..Sk` и зоны помех |

## 3. Идея задачи и математическая модель `beacon_geometry`

Задача относится к **Типу 3** паспорта задач SiriusGate («Поиск оптимального решения при известных правилах») и формализует задачу взвешенного геометрического покрытия множества точек (*Weighted Geometric Set Cover* с угловыми ограничениями и эллиптической областью запрета).

Дано:
- множество контрольных точек $T = \{T_1, \dots, T_m\} \subset \mathbb{Z}^2$ внутри полигона $[0, 10] \times [0, 8]$;
- множество опорных узлов $S = \{S_1, \dots, S_k\} \subset \mathbb{Z}^2$;
- эллипс помех $E(c_x, c_y, r_x, r_y, \varphi)$: узел $s \in S$ заблокирован, если в локальных повёрнутых координатах $(x', y')$ выполнено $(x'/r_x)^2 + (y'/r_y)^2 \le 1$;
- каталог типов маяков $B$, где каждый тип $b \in B$ задаётся формой (`circle` или `sector`), радиусом $R_b$, угловым диапазоном $[\alpha_1, \alpha_2]$, стоимостью $w_b \in \mathbb{N}$ и лимитом $L_b$;
- ограничение на общее число маяков $K_{\max}$.

Требуется найти частичное отображение $f: S_{\text{active}} \rightharpoonup B$ такое, что:
1. $|f| \le K_{\max}$ и $|\{s : f(s) = b\}| \le L_b$ для каждого $b \in B$;
2. каждая точка $t \in T$ покрыта хотя бы одним установленным маяком $(s, f(s))$;
3. суммарная стоимость $W(f) = \sum_{s \in \operatorname{dom}(f)} w_{f(s)}$ **минимальна**.

### Точный решатель и валидация единственности (`validate_variant`)

Для проверки варианта реализован точный алгоритм **метода ветвей и границ (Branch-and-Bound)** над битовыми масками покрытия (`_solve_exact`):

- Для каждого активного узла заранее вычисляются битовые маски `cover_mask` и суффиксные объединения `suffix_union[idx]`.
- Ветвь отсекается, если `(covered | suffix_union[idx]) != full_mask` или `cost > best_cost`.
- В отличие от классического поиска одного оптимума, ветви с `cost == best_cost` **не отсекаются до нахождения второго оптимального решения**, что позволяет точно вычислять `optimal_count`.
- Метод `validate_variant` принимает вариант **только при выполнении всех условий**:
  1. существует допустимое покрытие (`optimal_cost is not None`);
  2. оптимальная расстановка **строго единственна** (`optimal_count == 1`);
  3. оптимум нетривиален (`min_opt_beacons <= len(opt) <= max_beacons`);
  4. на уровнях 2–5 в оптимуме участвует секторный маяк;
  5. на уровнях 4–5 дополнительно проверяется «ловушка жадности» — наивный жадный алгоритм (`_solve_greedy_cost`) либо не находит решения, либо даёт стоимость строго выше $C^*$ (или существует $\ge 2$ субоптимальных покрытий).

## 4. Политика безопасности и автоматическая проверка

Перед подключением каждого плагина `sirius_gate_toolkit.loader` выполняет двухэтапную проверку:

1. **Статический AST-анализ** (`check_plugin_source_static`):
   - запрещены любые сторонние пакеты (кроме stdlib и `sirius_gate_toolkit`);
   - заблокированы модули ФС, сети, БД, процессов и интроспекции (`os`, `sys`, `pathlib`, `socket`, `urllib`, `sqlite3`, `subprocess`, `importlib`, `secrets` и др.);
   - запрещены импорты ядра (`app.*`) и других плагинов;
   - запрещены прямые вызовы глобального `random.*` (только переданный `rng`);
   - запрещены `open`, `eval`, `exec`, `__import__`, браузерный код (`<script`, `javascript:`, `onclick=`, `window.`, `document.`) и мутабельные глобальные переменные.
2. **Динамическая проверка под таймаутом** (`validate_plugin_behavior`, лимит 2 с на вызов):
   - совместимость `meta.toolkit_version == TOOLKIT_VERSION`;
   - побайтовая воспроизводимость (детерминированность) на всех 5 уровнях сложности;
   - успешное прохождение `validate_variant`;
   - валидность `SceneDescriptor` и допустимость всех типов примитивов;
   - отсутствие утечек скрытого ответа в `public_state` и `get_model_context`;
   - принятие эталонного ответа и отклонение заведомо неверного ответа в `check_answer`.

### Запуск автоматической проверки и подключение плагина

```bash
# Автоматическая проверка плагина из CLI с экспортом отчёта
cd backend
.venv/bin/python -m sirius_gate_toolkit.cli check plugins/beacon_geometry.py \
  --seeds 5 \
  --report ../docs/plugins/beacon_geometry_verification_report.md

# Запуск платформы с подключением каталога плагинов (Linux / WSL)
PLUGINS_DIR=./plugins .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

Подключение нового плагина сводится к помещению одного `.py`-файла в каталог `backend/plugins/` — **никакие файлы ядра или веб-клиента изменять не требуется**.
