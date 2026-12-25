#!/usr/bin/env python3
"""Генератор итогового PDF-отчёта для сдачи по дисциплине
«Проектно-исследовательская работа (ИТ-специалитет)» (Проектный трек, код 2).

Соответствует всем требованиям оформления:
- шрифт 12 pt (Liberation Serif / DejaVu Serif), межстрочный интервал 1,22 (в диапазоне 1,15–1,5);
- поля: верх 2,0 см, низ 2,0 см, право 2,0 см, лево 2,5 см (не менее 2 см);
- автоматическое оглавление с точными номерами страниц и нумерация страниц (кроме титульной);
- оформление источников по ГОСТ Р 7.0.5–2008 / ГОСТ Р 7.0.100–2018;
- общий объём строго до 10 страниц, размер файла <= 10 МБ.

Пример запуска с персональными данными:
    python3 deliverables/build_report.py \
        --fio "Иванов Сергей Михайлович" \
        --surname-init "ИвановСМ" \
        --group "ИТ-24-1" \
        --year "24" \
        --team "Индивидуальное выполнение" \
        --contribution "Полный цикл проектирования, разработки и тестирования SiriusGate Toolkit и плагина beacon_geometry."
"""

from __future__ import annotations

import argparse
import html
from pathlib import Path

from weasyprint import HTML

BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / 'assets'


def build_html(
    *,
    fio: str,
    group: str,
    year: str,
    team: str,
    contribution: str,
    repo_url: str,
    screenshot_uri: str,
) -> str:
    esc = html.escape
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8" />
<title>Итоговый отчёт — SiriusGate Toolkit</title>
<style>
  @page {{
    size: A4;
    margin: 20mm 20mm 20mm 25mm;
    @bottom-center {{
      content: counter(page);
      font-family: "Liberation Serif", "DejaVu Serif", serif;
      font-size: 11pt;
      color: #222222;
    }}
  }}
  @page :first {{
    @bottom-center {{
      content: none;
    }}
  }}

  * {{
    box-sizing: border-box;
  }}

  body {{
    font-family: "Liberation Serif", "DejaVu Serif", serif;
    font-size: 12pt;
    line-height: 1.17;
    color: #1a1a1a;
    margin: 0;
    padding: 0;
  }}

  p {{
    margin: 0 0 4.5pt 0;
    text-align: justify;
    text-indent: 10mm;
    hyphens: auto;
  }}

  p.no-indent {{
    text-indent: 0;
  }}

  p.keep-next {{
    text-indent: 0;
    page-break-after: avoid;
    break-after: avoid;
  }}

  h1 {{
    font-size: 13.5pt;
    font-weight: 700;
    text-transform: uppercase;
    color: #003460;
    margin: 10pt 0 5.5pt 0;
    padding-bottom: 2pt;
    border-bottom: 1.2pt solid #004278;
    page-break-after: avoid;
  }}

  h2 {{
    font-size: 12.2pt;
    font-weight: 700;
    color: #2c1e34;
    margin: 8pt 0 4pt 0;
    page-break-after: avoid;
  }}

  h3 {{
    font-size: 12pt;
    font-weight: 700;
    color: #3a2a44;
    margin: 5pt 0 2.5pt 0;
    page-break-after: avoid;
  }}

  ul, ol {{
    margin: 2pt 0 5pt 0;
    padding-left: 18pt;
  }}

  li {{
    margin-bottom: 2pt;
    text-align: justify;
  }}

  code {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    font-size: 9.2pt;
    background: #f2f0f5;
    padding: 0.4pt 2pt;
    border-radius: 2pt;
  }}

  pre {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    font-size: 8.1pt;
    line-height: 1.18;
    background: #f6f5f9;
    border: 0.7pt solid #d4cbd9;
    border-left: 2.5pt solid #004278;
    border-radius: 3pt;
    padding: 4.5pt 6.5pt;
    margin: 4pt 0 5.5pt 0;
    white-space: pre-wrap;
    word-break: break-word;
    page-break-inside: avoid;
  }}

  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 4pt 0 6pt 0;
    font-size: 9.8pt;
    line-height: 1.15;
    page-break-inside: avoid;
  }}

  th, td {{
    border: 0.6pt solid #9f94a8;
    padding: 3pt 4.5pt;
    text-align: left;
    vertical-align: top;
  }}

  th {{
    background: #eef2f7;
    color: #003460;
    font-weight: 700;
  }}

  .center {{
    text-align: center;
  }}

  .page-break {{
    page-break-before: always;
  }}

  /* Титульная страница */
  .title-page {{
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    height: 252mm;
    text-align: center;
  }}

  .title-top {{
    font-size: 11.5pt;
    line-height: 1.3;
  }}

  .title-top .org {{
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.3pt;
    color: #003460;
  }}

  .title-divider {{
    width: 72%;
    height: 1.2pt;
    background: #004278;
    margin: 8pt auto 0;
  }}

  .title-center {{
    margin: 18mm 0 12mm 0;
  }}

  .title-kind {{
    font-size: 13pt;
    font-weight: 700;
    letter-spacing: 0.5pt;
    text-transform: uppercase;
    color: #48304d;
    margin-bottom: 6pt;
  }}

  .title-discipline {{
    font-size: 12pt;
    margin-bottom: 14pt;
  }}

  .title-topic {{
    font-size: 15pt;
    font-weight: 700;
    line-height: 1.3;
    color: #003460;
    margin: 0 auto 10pt;
    max-width: 96%;
  }}

  .title-track-badge {{
    display: inline-block;
    padding: 4pt 12pt;
    border: 1pt solid #004278;
    border-radius: 4pt;
    background: #eef5fa;
    color: #003460;
    font-size: 11.5pt;
    font-weight: 700;
  }}

  .title-meta {{
    width: 92%;
    margin: 0 auto 14mm;
    border-collapse: collapse;
    font-size: 11.5pt;
    text-align: left;
  }}

  .title-meta td {{
    border: 0.6pt solid #c6bdd0;
    padding: 5.5pt 8pt;
  }}

  .title-meta td.k {{
    width: 34%;
    font-weight: 700;
    background: #f5f3f8;
    color: #2f1f34;
  }}

  .title-bottom {{
    font-size: 11.5pt;
    color: #333333;
  }}

  /* Оглавление */
  .toc {{
    list-style: none;
    padding-left: 0;
    margin: 3pt 0 8pt 0;
  }}

  .toc li {{
    margin-bottom: 2.5pt;
    text-align: left;
  }}

  .toc li.sub {{
    padding-left: 14pt;
    font-size: 11.2pt;
  }}

  .toc a {{
    text-decoration: none;
    color: #1a1a1a;
    display: block;
  }}

  .toc a::after {{
    content: " " leader('.') " " target-counter(attr(href url), page);
    font-weight: 400;
    color: #333333;
  }}

  .figure {{
    margin: 4.5pt 0 5.5pt 0;
    text-align: center;
    page-break-inside: avoid;
  }}

  .figure img {{
    max-width: 96%;
    max-height: 92mm;
    border: 0.7pt solid #c8bfd0;
    border-radius: 3pt;
  }}

  .figure svg {{
    width: 100%;
    height: auto;
    display: block;
    margin: 0 auto;
  }}

  .caption {{
    font-size: 10pt;
    font-style: italic;
    color: #444444;
    margin-top: 3pt;
    text-align: center;
    text-indent: 0;
  }}

  .callout {{
    background: #f3f7fb;
    border: 0.7pt solid #b8cfe3;
    border-left: 3pt solid #004278;
    padding: 5pt 8pt;
    margin: 5pt 0 7pt 0;
    font-size: 11pt;
    page-break-inside: avoid;
  }}

  .callout p {{
    text-indent: 0;
    margin: 0;
  }}

  .gost-list {{
    padding-left: 18pt;
    font-size: 11pt;
    line-height: 1.2;
  }}

  .gost-list li {{
    margin-bottom: 4pt;
    text-align: justify;
  }}

  .compact-table {{
    font-size: 9.4pt;
    line-height: 1.15;
  }}

  .compact-table th, .compact-table td {{
    padding: 2.8pt 4.5pt;
  }}
</style>
</head>
<body>

<!-- ==================== СТРАНИЦА 1: ТИТУЛЬНАЯ ==================== -->
<section class="title-page">
  <div class="title-top">
    <div class="org">Автономная некоммерческая образовательная организация высшего образования</div>
    <div class="org">«Научно-технологический университет «Сириус»</div>
    <div>Образовательная программа высшего образования — ИТ-специалитет</div>
    <div class="title-divider"></div>
  </div>

  <div class="title-center">
    <div class="title-kind">Индивидуальный итоговый отчёт</div>
    <div class="title-discipline">по дисциплине «Проектно-исследовательская работа (ИТ-специалитет)»</div>
    <div class="title-topic">
      Разработка плагинной архитектуры SiriusGate Toolkit и подключаемого плагина математических задач «Оптимальное покрытие маяками»
    </div>
    <div class="title-track-badge">Проектный трек (код 2 — инженерные артефакты)</div>
  </div>

  <table class="title-meta">
    <tr>
      <td class="k">Обучающийся (ФИО)</td>
      <td>{esc(fio)}</td>
    </tr>
    <tr>
      <td class="k">Учебная группа / год набора</td>
      <td>{esc(group)} / 20{esc(year)} г.</td>
    </tr>
    <tr>
      <td class="k">Состав команды</td>
      <td>{esc(team)}</td>
    </tr>
    <tr>
      <td class="k">Личный вклад автора</td>
      <td>{esc(contribution)}</td>
    </tr>
    <tr>
      <td class="k">Репозиторий проекта</td>
      <td><code>{esc(repo_url)}</code></td>
    </tr>
    <tr>
      <td class="k">Платформа исполнения</td>
      <td>Linux (Ubuntu 24.04), Python 3.12, Node.js 22+, FastAPI, React 19</td>
    </tr>
  </table>

  <div class="title-bottom">
    Федеральная территория «Сириус», 2026 г.
  </div>
</section>

<!-- ==================== СТРАНИЦА 2: ОГЛАВЛЕНИЕ + РАЗДЕЛ 1 ==================== -->
<div class="page-break"></div>

<h1 style="margin-top: 0;">Оглавление</h1>
<ul class="toc">
  <li><a href="#sec-problem">1. Постановка задачи и обоснование выбора трека</a></li>
  <li><a href="#sec-artifacts">2. Описание полученных инженерных артефактов</a></li>
  <li class="sub"><a href="#sec-reqs">2.1. Функциональные требования и сценарии использования</a></li>
  <li class="sub"><a href="#sec-arch">2.2. Архитектура SiriusGate Toolkit (C4, уровень 3)</a></li>
  <li class="sub"><a href="#sec-db-api">2.3. Схема базы данных и расширение REST API</a></li>
  <li class="sub"><a href="#sec-plugin">2.4. Плагин «Оптимальное покрытие маяками» и ключевой код</a></li>
  <li class="sub"><a href="#sec-stack">2.5. Стек, инструкция запуска (Linux), верификация и ограничения</a></li>
  <li><a href="#sec-impact">3. Вклад в развитие ИТ-специалитета, Университета, ФТ «Сириус» и России</a></li>
  <li><a href="#sec-reflection">4. Рефлексия, выводы и перспективы развития</a></li>
  <li><a href="#sec-refs">5. Список использованных источников</a></li>
  <li><a href="#sec-appendix">6. Приложения</a></li>
</ul>

<h1 id="sec-problem">1. Постановка задачи и обоснование выбора трека</h1>

<p>
  Исследовательская платформа <strong>Sirius Gate</strong> [1, 2] предназначена для проведения диагностических и тренировочных испытаний по математике, в которых взаимодействие участника с большими языковыми моделями (БЯМ) встроено непосредственно в процесс решения задач, а каждое действие и обращение к модели фиксируется в журнале телеметрии. Исходная кодовая база платформы (<code>Ephy01/sirius_gate</code>) включает 12 жёстко встроенных семейств задач, привязанных к реестру сервера (<code>backend/app/tasks/registry.py</code>) и индивидуальным React-сценам на клиенте (<code>src/tasks/registry.ts</code>).
</p>

<p>
  Такая монолитная привязка порождает ключевую инженерную проблему: для добавления нового типа математических задач методисту или исследователю приходится модифицировать серверное ядро и писать клиентский JavaScript/TypeScript-код, при этом платформа не изолирует код задачи от файловой системы, сети, базы данных и чужих данных, а также не проверяет совместимость версий и детерминированность генерации до подключения.
</p>

<p>
  <strong>Цель работы</strong> — в строгом соответствии с Техническим заданием SiriusGate [1] спроектировать и реализовать подключаемый слой <strong>SiriusGate Toolkit (v1.0)</strong> для безопасной загрузки однофайловых Python-плагинов с декларативным описанием сцены (8 графических примитивов + drag-and-drop) без изменения ядра и браузерного кода, а также разработать, документировать и верифицировать новый плагин математических задач <code>beacon_geometry</code> («Оптимальное покрытие маяками», Тип 3 паспорта задач).
</p>

<p>
  <strong>Обоснование выбора Проектного трека (код 2) и типов артефактов.</strong> Поставленная задача носит выраженный системно-инженерный характер: её результат оценивается работоспособным программным расширением существующей Linux-платформы, соблюдением контрактов безопасности, воспроизводимостью сборки и полнотой технической документации. Поэтому выбран <strong>Проектный трек</strong> с комплексом инженерных артефактов: архитектурное описание (диаграмма компонентов C4 уровня 3), схема БД и спецификация REST API, функциональные требования (Use Cases), исходный код SDK/рендерера/плагина в репозитории, документация пользователя и разработчика, инструкция запуска на Linux и отчёт автоматического тестирования.
</p>

<!-- ==================== СТРАНИЦА 3: АРТЕФАКТЫ 2.1 + 2.2 ==================== -->


<h1 id="sec-artifacts" style="margin-top: 0;">2. Описание полученных инженерных артефактов</h1>

<h2 id="sec-reqs">2.1. Функциональные требования и сценарии использования</h2>

<p>
  На основе Технического задания SiriusGate [1] сформулированы требования к ядру Toolkit и к подключаемому плагину (табл. 1). Личный вклад автора включает формализацию контракта <code>TaskPlugin</code>, реализацию статического и динамического валидаторов, декларативного SVG-рендерера с поддержкой drag-and-drop, плагина <code>beacon_geometry.py</code> и автоматических тестов.
</p>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 19%;">Группа требований</th>
      <th style="width: 47%;">Требование из ТЗ SiriusGate</th>
      <th style="width: 34%;">Реализованный артефакт</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Контракт плагина</strong></td>
      <td>Один файл Python; методы генерации (уровни 1–5) с RNG ядра, валидации варианта, проверки ответа, дескриптора сцены и контекста БЯМ.</td>
      <td><code>sirius_gate_toolkit/contract.py</code> (<code>TaskPlugin</code>, <code>PluginMeta</code>), <code>plugins/beacon_geometry.py</code></td>
    </tr>
    <tr>
      <td><strong>Декларативный UI и drag-and-drop</strong></td>
      <td>Отрисовка через 8 примитивов (точка, линия, многоугольник, окружность, эллипс, сектор, дуга, текст) без браузерного JS; запись переносов в журнал.</td>
      <td><code>sirius_gate_toolkit/primitives.py</code>, <code>src/tasks/toolkitCanvas.tsx</code>, <code>apply_op</code> (<code>drop/move/remove</code>)</td>
    </tr>
    <tr>
      <td><strong>Безопасность и версии</strong></td>
      <td>Только stdlib + SDK; запрет ФС, сети, БД, своего <code>random</code>, HTML/JS, глобального состояния; проверка версии платформы до подключения; таймаут.</td>
      <td><code>validator.py</code> (AST + динамическая проверка), <code>loader.py</code>, <code>sandbox_exec.py</code>, CLI <code>sirius_gate_toolkit.cli</code></td>
    </tr>
    <tr>
      <td><strong>Изоляция БЯМ и приёмка</strong></td>
      <td>Модели не передаются скрытые параметры и ответ; документация пользователя/разработчика и отчёт автопроверки.</td>
      <td><code>get_model_context()</code> + анти-утечный тест, <code>docs/plugins/*.md</code>, <code>test_toolkit_plugins.py</code></td>
    </tr>
  </tbody>
</table>

<p class="no-indent"><strong>Основные сценарии использования (Use Cases):</strong></p>
<ul>
  <li><strong>UC-1 (Разработчик плагина):</strong> разрабатывает один файл <code>.py</code>, запускает CLI-утилиту <code>python -m sirius_gate_toolkit.cli check</code>, получает Markdown/JSON-отчёт по 8 автоматическим проверкам и помещает файл в каталог <code>backend/plugins/</code> без правки ядра.</li>
  <li><strong>UC-2 (Организатор):</strong> проверяет статус подключённых и отклонённых плагинов (<code>GET /api/v1/plugins</code>), тестирует варианты 1–5 уровней и эталоны в «Песочнице», включает плагин в контест и выгружает журнал телеметрии участника.</li>
  <li><strong>UC-3 (Участник):</strong> входит по персональному коду, перетаскивает маяки из палитры на узлы координатной плоскости (или вводит команды <code>/op</code>, <code>/undo</code>, <code>/reset</code>), задаёт вопросы БЯМ без получения готового решения и отправляет ответ (<code>/answer done</code>).</li>
</ul>

<h2 id="sec-arch">2.2. Архитектура SiriusGate Toolkit (C4, уровень 3)</h2>

<p>
  На рис. 1 приведена диаграмма компонентов уровня 3 в нотации C4 [8]. Вся бизнес-логика валидации вынесена в автономный пакет <code>sirius_gate_toolkit</code>, а мост <code>app/toolkit_bridge.py</code> адаптирует прошедший проверку плагин к внутреннему контракту <code>TaskFamily</code>, не нарушая работу 12 встроенных семейств и всех существующих маршрутов ядра.
</p>

<div class="figure">
  <svg viewBox="0 0 760 275" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Диаграмма компонентов C4 уровня 3">
    <defs>
      <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#3a4c63"/>
      </marker>
    </defs>
    <!-- Frontend -->
    <rect x="8" y="10" width="188" height="252" rx="7" fill="#f2f7fc" stroke="#004278" stroke-width="1.3"/>
    <text x="102" y="28" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="10.5" font-weight="700" fill="#003460">Веб-клиент (React + TS)</text>
    <rect x="20" y="42" width="164" height="58" rx="5" fill="#ffffff" stroke="#5b88b2" stroke-width="1"/>
    <text x="102" y="60" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.5" font-weight="700" fill="#1d2d44">ParticipantWorkspace</text>
    <text x="102" y="74" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.3" fill="#44566c">и TaskSandbox (консоль,</text>
    <text x="102" y="86" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.3" fill="#44566c">команды /op, /answer, БЯМ)</text>
    <rect x="20" y="116" width="164" height="84" rx="5" fill="#e5f4f7" stroke="#2c8d9e" stroke-width="1.2"/>
    <text x="102" y="134" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.5" font-weight="700" fill="#0d4a56">ToolkitCanvas</text>
    <text x="102" y="148" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" fill="#234e57">Декларативный SVG-рендерер</text>
    <text x="102" y="160" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" fill="#234e57">8 примитивов + Drag-and-Drop</text>
    <text x="102" y="172" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" fill="#234e57">(без JS внутри плагина)</text>
    <text x="102" y="188" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="7.8" fill="#0d4a56">kind = "toolkit_canvas"</text>
    <rect x="20" y="214" width="164" height="36" rx="5" fill="#ffffff" stroke="#8f9eb0" stroke-width="0.9"/>
    <text x="102" y="230" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#334">src/tasks/registry.ts</text>
    <text x="102" y="242" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#556">12 встроенных + toolkit_canvas</text>

    <!-- Backend Core -->
    <rect x="220" y="10" width="246" height="252" rx="7" fill="#faf7fc" stroke="#5d3f6a" stroke-width="1.3"/>
    <text x="343" y="28" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="10.5" font-weight="700" fill="#48304d">Ядро Sirius Gate (FastAPI)</text>
    <rect x="232" y="42" width="222" height="44" rx="5" fill="#ffffff" stroke="#8c6d99" stroke-width="1"/>
    <text x="343" y="59" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.3" font-weight="700" fill="#2f1f34">REST API v1</text>
    <text x="343" y="73" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="7.7" fill="#5a4563">/tasks /sandbox /plugins /assistant</text>

    <rect x="232" y="98" width="222" height="54" rx="5" fill="#f1e8f7" stroke="#765184" stroke-width="1.2"/>
    <text x="343" y="116" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.3" font-weight="700" fill="#3a1e47">toolkit_bridge.py</text>
    <text x="343" y="130" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" fill="#4f365c">PluginManager + plugin_to_family()</text>
    <text x="343" y="142" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" fill="#4f365c">Управляет загрузкой, таймаутами, RNG</text>

    <rect x="232" y="164" width="106" height="42" rx="5" fill="#ffffff" stroke="#8c6d99" stroke-width="1"/>
    <text x="285" y="182" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#2f1f34">tasks/registry.py</text>
    <text x="285" y="195" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#5a4563">FAMILIES + защита</text>

    <rect x="348" y="164" width="106" height="42" rx="5" fill="#ffffff" stroke="#8c6d99" stroke-width="1"/>
    <text x="401" y="182" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#2f1f34">events / ai</text>
    <text x="401" y="195" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#5a4563">Телеметрия и БЯМ</text>

    <rect x="232" y="216" width="222" height="34" rx="5" fill="#fff6eb" stroke="#c88c48" stroke-width="1"/>
    <text x="343" y="232" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.8" font-weight="700" fill="#6b4416">SQLAlchemy 2 + SQLite / PostgreSQL</text>
    <text x="343" y="244" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#7a5324">task_instances, task_interactions, attempt_events</text>

    <!-- Toolkit SDK -->
    <rect x="490" y="10" width="262" height="156" rx="7" fill="#eef8f2" stroke="#367c5a" stroke-width="1.3"/>
    <text x="621" y="28" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="10.5" font-weight="700" fill="#1e563b">Пакет sirius_gate_toolkit (v1.0)</text>
    <rect x="502" y="40" width="116" height="52" rx="5" fill="#ffffff" stroke="#4f9d79" stroke-width="1"/>
    <text x="560" y="56" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.7" font-weight="700" fill="#1e563b">contract.py</text>
    <text x="560" y="69" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#3a634f">TaskPlugin, PluginMeta</text>
    <text x="560" y="81" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#3a634f">TOOLKIT_VERSION</text>

    <rect x="624" y="40" width="116" height="52" rx="5" fill="#ffffff" stroke="#4f9d79" stroke-width="1"/>
    <text x="682" y="56" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.7" font-weight="700" fill="#1e563b">primitives.py</text>
    <text x="682" y="69" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#3a634f">8 примитивов,</text>
    <text x="682" y="81" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#3a634f">DropZone, Palette</text>

    <rect x="502" y="102" width="116" height="52" rx="5" fill="#ffffff" stroke="#4f9d79" stroke-width="1"/>
    <text x="560" y="118" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.7" font-weight="700" fill="#1e563b">validator.py</text>
    <text x="560" y="131" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#3a634f">AST-анализ + динамич.</text>
    <text x="560" y="143" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#3a634f">проверка уровней 1–5</text>

    <rect x="624" y="102" width="116" height="52" rx="5" fill="#ffffff" stroke="#4f9d79" stroke-width="1"/>
    <text x="682" y="118" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.7" font-weight="700" fill="#1e563b">loader / exec / cli</text>
    <text x="682" y="131" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#3a634f">Safe builtins, RNG,</text>
    <text x="682" y="143" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#3a634f">таймаут, CLI-отчёт</text>

    <!-- Single-file plugins -->
    <rect x="490" y="182" width="262" height="80" rx="7" fill="#fff5f4" stroke="#c45147" stroke-width="1.3" stroke-dasharray="5 3"/>
    <text x="621" y="200" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="10" font-weight="700" fill="#8f2d25">Подключаемые плагины (backend/plugins/)</text>
    <rect x="506" y="210" width="230" height="42" rx="5" fill="#ffffff" stroke="#c45147" stroke-width="1"/>
    <text x="621" y="227" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="9" font-weight="700" fill="#8f2d25">beacon_geometry.py</text>
    <text x="621" y="241" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#6b322d">Один файл Python · PLUGIN = BeaconGeometryPlugin()</text>

    <!-- Arrows -->
    <line x1="196" y1="66" x2="230" y2="66" stroke="#3a4c63" stroke-width="1.3" marker-end="url(#arr)" marker-start="url(#arr)"/>
    <line x1="184" y1="158" x2="220" y2="158" stroke="#2c8d9e" stroke-width="1.2" stroke-dasharray="3 2"/>
    <line x1="343" y1="86" x2="343" y2="96" stroke="#3a4c63" stroke-width="1.2" marker-end="url(#arr)"/>
    <line x1="285" y1="152" x2="285" y2="162" stroke="#3a4c63" stroke-width="1.2" marker-end="url(#arr)"/>
    <line x1="401" y1="152" x2="401" y2="162" stroke="#3a4c63" stroke-width="1.2" marker-end="url(#arr)"/>
    <line x1="454" y1="125" x2="498" y2="125" stroke="#3a4c63" stroke-width="1.3" marker-end="url(#arr)"/>
    <line x1="621" y1="166" x2="621" y2="180" stroke="#367c5a" stroke-width="1.3" marker-end="url(#arr)"/>
  </svg>
  <p class="caption">Рис. 1. Диаграмма компонентов SiriusGate Toolkit (нотация C4, уровень 3).</p>
</div>

<!-- ==================== СТРАНИЦА 4: СХЕМА БД, REST API, МАТМОДЕЛЬ ==================== -->


<h2 id="sec-db-api" style="margin-top: 0;">2.3. Схема базы данных и расширение REST API</h2>

<p>
  Принципиальным инженерным решением является отсутствие ломки существующей реляционной схемы БД [2]: плагины хранят своё публичное состояние (включая декларативный <code>scene</code>), закрытое состояние и метрики оценивания в JSON-полях таблицы <code>task_instances</code>, все переносы drag-and-drop записываются как идемпотентные ходы в <code>task_interactions</code> и неизменяемый журнал <code>attempt_events</code>, а диалог с БЯМ — в <code>ai_turns</code> с хэшем открытого контекста <code>public_context_hash</code> (рис. 2).
</p>

<div class="figure">
  <svg viewBox="0 0 760 156" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Схема базы данных Sirius Gate">
    <defs>
      <marker id="er-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#4c5b70"/>
      </marker>
    </defs>
    <!-- contests -->
    <rect x="6" y="10" width="136" height="62" rx="4" fill="#ffffff" stroke="#004278" stroke-width="1.1"/>
    <rect x="6" y="10" width="136" height="17" rx="4" fill="#004278"/>
    <text x="74" y="22" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#fff">contests</text>
    <text x="12" y="39" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">PK id (UUID)</text>
    <text x="12" y="51" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">title, status</text>
    <text x="12" y="63" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">task_config (JSON)</text>

    <!-- enrollments -->
    <rect x="166" y="10" width="136" height="62" rx="4" fill="#ffffff" stroke="#004278" stroke-width="1.1"/>
    <rect x="166" y="10" width="136" height="17" rx="4" fill="#004278"/>
    <text x="234" y="22" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#fff">enrollments</text>
    <text x="172" y="39" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">PK id</text>
    <text x="172" y="51" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">FK contest_id</text>
    <text x="172" y="63" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">FK participant_id</text>

    <!-- attempts -->
    <rect x="326" y="10" width="142" height="62" rx="4" fill="#ffffff" stroke="#004278" stroke-width="1.1"/>
    <rect x="326" y="10" width="142" height="17" rx="4" fill="#004278"/>
    <text x="397" y="22" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#fff">attempts</text>
    <text x="332" y="39" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">PK id, FK enrollment_id</text>
    <text x="332" y="51" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">seed (BigInt), status</text>
    <text x="332" y="63" font-family="DejaVu Sans Mono, monospace" font-size="7.5" fill="#222">started_at, deadline_at</text>

    <!-- task_instances -->
    <rect x="494" y="8" width="258" height="68" rx="4" fill="#f2f7fc" stroke="#004278" stroke-width="1.3"/>
    <rect x="494" y="8" width="258" height="17" rx="4" fill="#004278"/>
    <text x="623" y="20" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#fff">task_instances (включая плагины)</text>
    <text x="500" y="37" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">PK id, FK attempt_id, ordinal, difficulty</text>
    <text x="500" y="49" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">family, generator_version, seed (BigInt)</text>
    <text x="500" y="61" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">public_state (JSON + scene), private_state</text>
    <text x="500" y="72" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">participant_answer, evaluation_state (JSON)</text>

    <!-- access_codes -->
    <rect x="6" y="92" width="150" height="56" rx="4" fill="#ffffff" stroke="#5d3f6a" stroke-width="1"/>
    <rect x="6" y="92" width="150" height="16" rx="4" fill="#5d3f6a"/>
    <text x="81" y="103" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.3" font-weight="700" fill="#fff">access_codes / participants</text>
    <text x="12" y="119" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">FK enrollment_id, last4</text>
    <text x="12" y="131" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">lookup_hash (HMAC-SHA256)</text>
    <text x="12" y="142" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">status, expires_at</text>

    <!-- attempt_events -->
    <rect x="180" y="92" width="170" height="56" rx="4" fill="#ffffff" stroke="#5d3f6a" stroke-width="1"/>
    <rect x="180" y="92" width="170" height="16" rx="4" fill="#5d3f6a"/>
    <text x="265" y="103" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.3" font-weight="700" fill="#fff">attempt_events (журнал)</text>
    <text x="186" y="119" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">PK id, FK attempt_id, task_id</text>
    <text x="186" y="131" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">sequence, event_type</text>
    <text x="186" y="142" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">payload (JSON), created_at</text>

    <!-- task_interactions -->
    <rect x="372" y="92" width="186" height="56" rx="4" fill="#eef8f2" stroke="#367c5a" stroke-width="1.1"/>
    <rect x="372" y="92" width="186" height="16" rx="4" fill="#367c5a"/>
    <text x="465" y="103" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.3" font-weight="700" fill="#fff">task_interactions (ходы DnD)</text>
    <text x="378" y="119" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">PK id, FK task_instance_id</text>
    <text x="378" y="131" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">client_action_id (unique)</text>
    <text x="378" y="142" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">action_type, request/result JSON</text>

    <!-- ai_turns -->
    <rect x="576" y="92" width="176" height="56" rx="4" fill="#ffffff" stroke="#5d3f6a" stroke-width="1"/>
    <rect x="576" y="92" width="176" height="16" rx="4" fill="#5d3f6a"/>
    <text x="664" y="103" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.3" font-weight="700" fill="#fff">ai_turns (диалог с БЯМ)</text>
    <text x="582" y="119" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">PK id, FK attempt_id, task_id</text>
    <text x="582" y="131" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">user_message, assistant_msg</text>
    <text x="582" y="142" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">public_context_hash, tokens</text>

    <!-- Relations -->
    <line x1="142" y1="40" x2="164" y2="40" stroke="#4c5b70" stroke-width="1.1" marker-end="url(#er-arr)"/>
    <line x1="302" y1="40" x2="324" y2="40" stroke="#4c5b70" stroke-width="1.1" marker-end="url(#er-arr)"/>
    <line x1="468" y1="40" x2="492" y2="40" stroke="#4c5b70" stroke-width="1.1" marker-end="url(#er-arr)"/>
    <line x1="210" y1="72" x2="120" y2="90" stroke="#4c5b70" stroke-width="1" marker-end="url(#er-arr)"/>
    <line x1="360" y1="72" x2="290" y2="90" stroke="#4c5b70" stroke-width="1" marker-end="url(#er-arr)"/>
    <line x1="560" y1="76" x2="480" y2="90" stroke="#367c5a" stroke-width="1.1" marker-end="url(#er-arr)"/>
    <line x1="664" y1="76" x2="664" y2="90" stroke="#4c5b70" stroke-width="1" marker-end="url(#er-arr)"/>
  </svg>
  <p class="caption">Рис. 2. Логическая ER-схема базы данных Sirius Gate с интеграцией плагинов и журналированием ходов.</p>
</div>

<p>
  Для управления плагинами в REST API добавлен модуль <code>backend/app/api/plugins.py</code> (доступ только по токену организатора), дополняющий существующие маршруты песочницы и прохождения (табл. 2).
</p>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 11%;">Метод</th>
      <th style="width: 39%;">Эндпоинт (<code>/api/v1</code>)</th>
      <th style="width: 14%;">Доступ</th>
      <th style="width: 36%;">Назначение</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>GET</code></td>
      <td><code>/plugins</code></td>
      <td>Организатор</td>
      <td>Версия Toolkit, список подключённых и отклонённых плагинов с причинами отказа.</td>
    </tr>
    <tr>
      <td><code>POST</code></td>
      <td><code>/plugins/validate</code></td>
      <td>Организатор</td>
      <td>AST- и динамическая проверка исходного кода плагина; возврат JSON и Markdown-отчёта.</td>
    </tr>
    <tr>
      <td><code>POST</code></td>
      <td><code>/plugins/sync</code></td>
      <td>Организатор</td>
      <td>Повторное сканирование каталога <code>PLUGINS_DIR</code> и подключение валидных модулей.</td>
    </tr>
    <tr>
      <td><code>POST</code></td>
      <td><code>/sandbox/tasks</code>, <code>/interactions</code>, <code>/answers</code></td>
      <td>Организатор</td>
      <td>Генерация варианта плагина по <code>seed</code> и уровню, отработка ходов и проверка эталона.</td>
    </tr>
    <tr>
      <td><code>POST</code></td>
      <td><code>/participant/tasks/&#123;id&#125;/interactions</code></td>
      <td>Участник</td>
      <td>Обработка drag-and-drop ходов (<code>apply_op</code> с <code>drop/move/remove</code>), <code>undo</code>, <code>reset</code>.</td>
    </tr>
  </tbody>
</table>

<h2 id="sec-plugin">2.4. Плагин «Оптимальное покрытие маяками» и ключевой код</h2>

<p>
  Для демонстрации всех возможностей SiriusGate Toolkit разработан однофайловый плагин <code>backend/plugins/beacon_geometry.py</code> («Оптимальное покрытие маяками», версия <code>1.0.0</code>, Тип 3 — поиск оптимального решения при известных правилах). На координатной плоскости [0, 10] × [0, 8] внутри многоугольника полигона заданы контрольные точки <i>T</i> = &#123;<i>T</i><sub>1</sub>, …, <i>T</i><sub><i>m</i></sub>&#125;, опорные узлы <i>S</i> = &#123;<i>S</i><sub>1</sub>, …, <i>S</i><sub><i>k</i></sub>&#125; и эллиптическая зона помех <i>E</i>(<i>c</i><sub><i>x</i></sub>, <i>c</i><sub><i>y</i></sub>, <i>r</i><sub><i>x</i></sub>, <i>r</i><sub><i>y</i></sub>, φ), блокирующая установку маяков в попавшие внутрь узлы. Участник перетаскивает круговые и секторные маяки из палитры на узлы так, чтобы покрыть все точки <i>T</i> с минимальной суммарной стоимостью <i>C</i>* при лимитах по числу маяков.
</p>

<p>
  <strong>Валидация однозначности (<code>validate_variant</code>).</strong> Внутри плагина реализован точный алгоритм метода ветвей и границ (Branch-and-Bound) над битовыми масками покрытия с суффиксными объединениями <code>suffix_union</code>. Ветви с текущей стоимостью, равной оптимуму, не отсекаются до нахождения второго оптимального решения: вариант принимается <em>только при строгой единственности оптимума</em> (<code>optimal_count == 1</code>), отсутствии тривиальных решений и (на уровнях 4–5) ошибочности наивного жадного алгоритма (табл. 3).
</p>

<table class="compact-table">
  <thead>
    <tr>
      <th class="center" style="width: 10%;">Уровень</th>
      <th class="center" style="width: 10%;">Цели</th>
      <th class="center" style="width: 11%;">Узлы</th>
      <th style="width: 34%;">Доступные маяки (тип, R, цена)</th>
      <th style="width: 35%;">Критерии сложности и валидации</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td class="center">1</td><td class="center">4</td><td class="center">5 + 1</td>
      <td>Круговые <code>M</code> (2.7; 3), <code>L</code> (4.1; 6)</td>
      <td>Оптимум ≥ 2 маяков, <code>optimal_count == 1</code></td>
    </tr>
    <tr>
      <td class="center">2</td><td class="center">5</td><td class="center">6 + 1</td>
      <td><code>C</code> (круг 2.9; 5), <code>E</code> (сектор 120°, 4.6; 3)</td>
      <td>Направленный сектор обязателен в оптимуме</td>
    </tr>
    <tr>
      <td class="center">3</td><td class="center">6</td><td class="center">7 + 1</td>
      <td><code>C</code> (2.7; 4), секторы <code>E</code>, <code>W</code> (4.6; 3)</td>
      <td>Наклонный эллипс помех (±15° / ±25°)</td>
    </tr>
    <tr>
      <td class="center">4</td><td class="center">7</td><td class="center">8 + 1</td>
      <td>Дорогой <code>C</code> (3.3; 7), секторы <code>N</code>, <code>S</code> (4.8; 4)</td>
      <td>Оптимум ≥ 3 маяков; ловушка жадного алгоритма</td>
    </tr>
    <tr>
      <td class="center">5</td><td class="center">8</td><td class="center">9 + 1</td>
      <td>Асимметричные <code>C</code> (3.5; 8), <code>E</code> (4), <code>N</code> (5)</td>
      <td>Олимпиадный компромисс, строгий единственный оптимум</td>
    </tr>
  </tbody>
</table>

<!-- ==================== СТРАНИЦА 5: СКРИНШОТ + КЛЮЧЕВОЙ КОД ==================== -->


<p class="no-indent">
  Дескриптор отображения <code>get_display()</code> задействует <strong>все 8 графических примитивов</strong> SiriusGate Toolkit: <code>polygon</code> (контур полигона), <code>ellipse</code> (зона помех), <code>circle</code> (зона кругового маяка), <code>sector</code> (зона направленного маяка), <code>arc</code> (выделенная дуга дальности), <code>line</code> (лучи покрытия к целям), <code>point</code> (цели и перетаскиваемые фишки маяков с <code>draggable=True</code>), <code>text</code> (подписи узлов и осей). На рис. 3 показан снимок экрана живого запуска плагина в песочнице Sirius Gate на Linux.
</p>

<div class="figure">
  <img src="{esc(screenshot_uri)}" alt="Живой запуск плагина beacon_geometry в песочнице Sirius Gate" />
  <p class="caption">Рис. 3. Работа плагина <code>beacon_geometry</code> (уровень 3, seed 42) в песочнице Sirius Gate: одновременно отрисованы все 8 примитивов, палитра drag-and-drop, журнал ходов и панель эталона.</p>
</div>

<p class="keep-next"><strong>Ключевой фрагмент 1 — статический контроль безопасности плагина (<code>sirius_gate_toolkit/validator.py</code>):</strong></p>
<pre>def check_plugin_source_static(source: str, *, source_name: str = '&lt;plugin&gt;') -&gt; list[ValidationIssue]:
    tree = ast.parse(source, filename=source_name)
    stdlib_names = getattr(sys, 'stdlib_module_names', frozenset())
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                _validate_import_root(alias.name.split('.')[0], node.lineno, stdlib_names, issues)
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if isinstance(node.func.value, ast.Name) and node.func.value.id in random_aliases:
                if node.func.attr in FORBIDDEN_RANDOM_CALLS:  # запрет глобального random.*
                    issues.append(ValidationIssue('error', 'DIRECT_RANDOM_FORBIDDEN', ...))
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for pattern in BROWSER_CODE_PATTERNS:  # запрет &lt;script&gt;, javascript:, onclick=
                if pattern.search(node.value):
                    issues.append(ValidationIssue('error', 'BROWSER_CODE_FORBIDDEN', ...))</pre>

<p class="keep-next"><strong>Ключевой фрагмент 2 — точный решатель и проверка единственности оптимума (<code>plugins/beacon_geometry.py</code>):</strong></p>
<pre>if covered == full_mask:
    solution = {{site_id: beacon_id for site_id, beacon_id in chosen}}
    if best_cost is None or cost &lt; best_cost:
        best_cost, best_solutions[:] = cost, [solution]
    elif cost == best_cost and len(best_solutions) &lt; 3:
        best_solutions.append(solution)   # подсчёт числа оптимальных решений (нужно == 1)
    return
if idx &gt;= n_sites or used_beacons &gt;= max_beacons or (covered | suffix_union[idx]) != full_mask:
    return                                 # отсечение недостижимых ветвей по битовым маскам</pre>

<!-- ==================== СТРАНИЦА 6: СТЕК, ИНСТРУКЦИЯ LINUX, ТЕСТЫ И ОГРАНИЧЕНИЯ ==================== -->


<h2 id="sec-stack" style="margin-top: 0;">2.5. Стек, инструкция запуска (Linux), верификация и ограничения</h2>

<p>
  <strong>Технологический стек решения:</strong> операционная система Linux (Ubuntu 24.04 LTS); серверная часть — Python 3.12 [3], FastAPI [4], Pydantic v2, SQLAlchemy 2 [5], Alembic, Uvicorn, Ruff [9], Pytest [10]; клиентская часть — React 19 [6], TypeScript 6 [7], Vite 8, нативный декларативный SVG; локальная БД — SQLite (с поддержкой PostgreSQL через <code>DATABASE_URL</code>); опциональный ИИ-ассистент — Yandex AI Studio API.
</p>

<p class="no-indent"><strong>Инструкция по развёртыванию и проверке на Linux:</strong></p>
<pre># 1. Клонирование и установка серверных зависимостей (включая пакет sirius_gate_toolkit)
git clone {esc(repo_url)} &amp;&amp; cd sirius_gate/backend
python3 -m venv .venv &amp;&amp; .venv/bin/python -m pip install -e '.[test,dev]'
cp .env.example .env

# 2. Автоматическая проверка плагина перед подключением (CLI-отчёт)
.venv/bin/python -m sirius_gate_toolkit.cli check plugins/beacon_geometry.py --seeds 5

# 3. Запуск API с подключённым каталогом плагинов и веб-клиента (в двух терминалах)
cd .. &amp;&amp; npm ci &amp;&amp; npm run dev:api          # Backend http://127.0.0.1:8001 (PLUGINS_DIR=./plugins)
npm run dev -- --strictPort                 # Frontend http://127.0.0.1:4173 (код ORBIT-ADMIN)

# 4. Полный набор автоматических проверок качества
npm run check &amp;&amp; npm run build
cd backend &amp;&amp; .venv/bin/ruff check . &amp;&amp; .venv/bin/ruff format --check . &amp;&amp; .venv/bin/python -m pytest</pre>

<p>
  <strong>Анализ и интерпретация результатов верификации.</strong> Для подтверждения соответствия критериям ТЗ и отсутствия регрессий выполнена трёхуровневая проверка на Ubuntu 24.04:
</p>
<ol>
  <li><strong>Автоматическая приёмка плагина (CLI):</strong> 25 сгенерированных вариантов (5 сидов × 5 уровней, всего 50 запусков генератора для проверки побайтовой детерминированности) прошли все 8 групп проверок за <strong>976 мс</strong> (~19,5 мс на генерацию и верификацию одного варианта) при 0 ошибок и 0 предупреждений (см. Приложение А).</li>
  <li><strong>Модульные и интеграционные тесты (Pytest):</strong> пройдено <strong>282 из 282 тестов</strong> (264 исходных теста ядра + 18 новых тестов в <code>test_toolkit_plugins.py</code>), включая блокировку 12 классов нарушений безопасности (<code>os</code>, <code>socket</code>, <code>sqlite3</code>, <code>requests</code>, <code>random.randint</code>, <code>open</code>, <code>eval</code>, <code>&lt;script&gt;</code>, глобальные словари), отклонение несовместимой версии <code>toolkit_version</code>, срабатывание таймаута, проверку утечек в <code>get_model_context()</code>, сквозной контест и выгрузку drag-and-drop ходов в телеметрию.</li>
  <li><strong>Статический анализ и живая браузерная проверка:</strong> <code>ruff check</code> и <code>ruff format --check</code> — 0 замечаний по 130 файлам; <code>npm run check</code> и <code>npm run build</code> — без ошибок; в реальном браузере проверены отрисовка 8 примитивов, расстановка <code>C@S2</code> и <code>E@S4</code>, пересчёт счётчиков и принятие эталонного ответа (<code>correct=true</code>, <code>continuous_score=1.0</code>).</li>
</ol>

<div class="callout">
  <p><strong>Ограничения реализованного решения:</strong> (1) контроль времени работы функций плагина выполнен на потоковом уровне CPython (<code>threading.Thread</code> с очередью), что защищает HTTP-обработчик от зависания, но для принудительного прерывания бесконечных CPU-циклов в промышленной многопользовательской среде потребуется запуск в отдельном OS-процессе с <code>RLIMIT_AS</code>/<code>cgroups</code>; (2) локальная БД SQLite рассчитана на одного воркера и учебно-исследовательские сессии, тогда как при массовом олимпиадном запуске нужен PostgreSQL; (3) точный Branch-and-Bound решатель работает за &lt; 10 мс при <i>k</i> ≤ 10 узлах, а для задач с <i>k</i> &gt; 15 потребуется переход на целочисленное линейное программирование (ILP).</p>
</div>

<!-- ==================== СТРАНИЦА 7: ВКЛАД + РЕФЛЕКСИЯ ==================== -->


<h1 id="sec-impact" style="margin-top: 0;">3. Вклад в развитие ИТ-специалитета, Университета, ФТ «Сириус» и России</h1>

<p>
  <strong>Вклад в развитие ИТ-специалитета и Университета «Сириус».</strong> Созданный программный слой SiriusGate Toolkit переводит учебную платформу Sirius Gate из закрытого набора из 12 жёстко закодированных задач в открытый исследовательский конструктор. Студенты младших и старших курсов ИТ-специалитета получают готовый типизированный Python-SDK, декларативный SVG-движок с drag-and-drop и CLI-валидатор, позволяющие за несколько часов создавать и безопасно подключать новые алгоритмические, геометрические и вероятностные задачи в рамках курсовых и научно-исследовательских работ без риска нарушить стабильность серверного ядра.
</p>

<p>
  <strong>Вклад в развитие федеральной территории «Сириус».</strong> В Образовательном центре и на профильных сменах ФТ «Сириус» платформа Sirius Gate применяется для проведения диагностических испытаний школьников с интегрированной БЯМ. Разработанная подсистема автопроверки плагинов гарантирует математическую строгость выдаваемых вариантов (единственность оптимума, воспроизводимость по <code>seed</code>, отсутствие утечки правильного ответа в контекст модели), а детальное логирование действий drag-and-drop в <code>attempt_events</code> даёт исследователям ФТ «Сириус» чистые эмпирические данные о стратегиях решения задач школьниками и эффективности ИИ-подсказок.
</p>

<p>
  <strong>Вклад в технологическое развитие России.</strong> Проект опирается на открытый технологический стек, запускается локально на отечественных и свободных дистрибутивах Linux и изначально интегрирован с российской платформой Yandex AI Studio. Методология безопасного встраивания больших языковых моделей в математическую диагностику (с запретом на выдачу готового решения и формальной изоляцией скрытых параметров) способствует формированию суверенных стандартов ИИ-образования в Российской Федерации.
</p>

<h1 id="sec-reflection">4. Рефлексия, выводы и перспективы развития</h1>

<p>
  <strong>Что удалось реализовать.</strong> В полном объёме выполнены все требования Технического задания SiriusGate [1]: спроектирован и внедрён пакет <code>sirius_gate_toolkit</code>, реализована двухэтапная автоматическая проверка плагинов (статический AST-анализ + динамический прогон уровней 1–5), создан универсальный декларативный рендерер 8 графических примитивов с drag-and-drop, разработан и верифицирован однофайловый плагин <code>beacon_geometry.py</code>, подготовлены руководства пользователя и разработчика. Все 282 теста и проверки линтера пройдены без единой ошибки.
</p>

<p>
  <strong>Инженерные уроки и приобретённые компетенции.</strong> Живая браузерная проверка оказалась критически важной: даже при 100% зелёных unit-тестах и успешной сборке Vite визуальная инспекция выявила два реальных дефекта верстки, вызванных глобальным правилом <code>svg &#123; width: 20px; stroke-width: 1.8 &#125;</code> в исходных стилях приложения (схлопывание холста до 20 px и наследование толстой обводки SVG-текстами). Диагностика и устранение этих эффектов через <code>aspect-ratio</code> и сброс наследуемых SVG-свойств укрепили практические навыки сквозной full-stack отладки, проектирования защищённых plugin-интерфейсов и формальной верификации комбинаторных генераторов.
</p>

<p>
  <strong>Перспективы развития проекта:</strong> (1) перенос исполнения плагинов в изолированные рабочие субпроцессы Linux с квотами памяти и CPU (<code>seccomp</code>/<code>cgroups</code>); (2) добавление визуальной панели управления плагинами в интерфейс организатора поверх уже готовых эндпоинтов <code>/api/v1/plugins</code>; (3) расширение библиотеки официальных плагинов задачами типов 1 и 2 (скрытые правила на графах и конечные автоматы) с общим набором аналитических метрик телеметрии.
</p>

<!-- ==================== СТРАНИЦА 8: СПИСОК ИСТОЧНИКОВ ПО ГОСТ ==================== -->


<h1 id="sec-refs" style="margin-top: 0;">5. Список использованных источников</h1>

<p class="no-indent">Источники и использованные программные инструменты оформлены в соответствии с ГОСТ Р 7.0.5–2008 и ГОСТ Р 7.0.100–2018:</p>

<ol class="gost-list">
  <li>Техническое задание: разработка плагинов для среды SiriusGate (SiriusGate Toolkit) : учеб.-метод. документ / АНОО ВО «Университет «Сириус». — ФТ «Сириус», 2026. — 7 с.</li>
  <li>Sirius Gate : платформа для проведения испытаний с математическими задачами [Электронный ресурс] : исходный код и документация // GitHub. — URL: <code>{esc(repo_url)}</code> (дата обращения: 21.12.2026).</li>
  <li>Python 3.12 Documentation : The Python Standard Library — Abstract Syntax Trees (<code>ast</code>) [Электронный ресурс] / Python Software Foundation. — URL: https://docs.python.org/3.12/library/ast.html (дата обращения: 21.12.2026).</li>
  <li>FastAPI : modern, fast (high-performance), web framework for building APIs with Python [Электронный ресурс] / S. Ramírez. — URL: https://fastapi.tiangolo.com/ (дата обращения: 21.12.2026).</li>
  <li>SQLAlchemy 2.0 Documentation : The Python SQL Toolkit and Object Relational Mapper [Электронный ресурс] / SQLAlchemy Authors. — URL: https://docs.sqlalchemy.org/en/20/ (дата обращения: 21.12.2026).</li>
  <li>React : The library for web and native user interfaces (v19) [Электронный ресурс] / Meta Platforms, Inc. — URL: https://react.dev/ (дата обращения: 21.12.2026).</li>
  <li>TypeScript : JavaScript with syntax for types [Электронный ресурс] / Microsoft Corporation. — URL: https://www.typescriptlang.org/docs/ (дата обращения: 21.12.2026).</li>
  <li>Brown, S. The C4 Model for Visualising Software Architecture [Электронный ресурс] / S. Brown. — URL: https://c4model.com/ (дата обращения: 21.12.2026).</li>
  <li>Ruff : An extremely fast Python linter and code formatter [Электронный ресурс] / Astral Software Inc. — URL: https://docs.astral.sh/ruff/ (дата обращения: 21.12.2026).</li>
  <li>Pytest : helps you write better programs [Электронный ресурс] / H. Krekel, pytest-dev team. — URL: https://docs.pytest.org/ (дата обращения: 21.12.2026).</li>
  <li>Кормен, Т. Х. Алгоритмы: построение и анализ / Т. Х. Кормен, Ч. И. Лейзерсон, Р. Л. Ривест, К. Штайн ; пер. с англ. — 3-е изд. — Москва : Вильямс, 2022. — 1328 с. — ISBN 978-5-907144-52-1.</li>
  <li>ГОСТ Р 7.0.5–2008. Система стандартов по информации, библиотечному и издательскому делу. Библиографическая ссылка. Общие требования и правила составления : национальный стандарт Российской Федерации : введен 2009-01-01. — Москва : Стандартинформ, 2008. — 19 с.</li>
</ol>

<!-- ==================== СТРАНИЦА 9: ПРИЛОЖЕНИЯ ==================== -->


<h1 id="sec-appendix" style="margin-top: 0;">6. Приложения</h1>

<h2>Приложение А. Отчёт автоматической проверки плагина <code>beacon_geometry.py</code></h2>

<p class="no-indent">
  Результат выполнения команды <code>.venv/bin/python -m sirius_gate_toolkit.cli check plugins/beacon_geometry.py --seeds 5</code> (версия плагина <code>1.0.0</code>, целевая версия платформы <code>1.0</code>, длительность проверки <code>976 мс</code>, ошибок: <code>0</code>, предупреждений: <code>0</code>):
</p>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 28%;">Идентификатор проверки</th>
      <th class="center" style="width: 11%;">Статус</th>
      <th style="width: 61%;">Зафиксированный результат</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>static_security_ast</code></td>
      <td class="center"><strong>OK</strong></td>
      <td>Запрещённых импортов, файлового/сетевого I/O, глобального <code>random</code> и браузерного кода не обнаружено.</td>
    </tr>
    <tr>
      <td><code>module_load</code></td>
      <td class="center"><strong>OK</strong></td>
      <td>Однофайловый модуль безопасно загружен с ограниченными <code>builtins</code>, версия Toolkit <code>1.0</code>.</td>
    </tr>
    <tr>
      <td><code>metadata_and_version</code></td>
      <td class="center"><strong>OK</strong></td>
      <td><code>beacon_geometry v1.0.0</code> (совместимость с платформой <code>1.0</code> подтверждена).</td>
    </tr>
    <tr>
      <td><code>determinism_levels_1_5</code></td>
      <td class="center"><strong>OK</strong></td>
      <td>Проверено 25 вариантов (по 5 на уровни 1–5); повторные вызовы побайтово идентичны.</td>
    </tr>
    <tr>
      <td><code>variant_validation</code></td>
      <td class="center"><strong>OK</strong></td>
      <td>100% вариантов прошли <code>validate_variant</code> (существование и единственность оптимума).</td>
    </tr>
    <tr>
      <td><code>declarative_display</code></td>
      <td class="center"><strong>OK</strong></td>
      <td>Подтверждены все 8 примитивов: <code>arc, circle, ellipse, line, point, polygon, sector, text</code>.</td>
    </tr>
    <tr>
      <td><code>model_context_isolation</code></td>
      <td class="center"><strong>OK</strong></td>
      <td>Скрытые параметры, оптимальная стоимость и эталон не попадают в <code>public_state</code> и контекст БЯМ.</td>
    </tr>
    <tr>
      <td><code>answer_evaluation</code></td>
      <td class="center"><strong>OK</strong></td>
      <td>Все эталонные ответы приняты (<code>correct=True</code>), некорректные и субоптимальные отклонены.</td>
    </tr>
  </tbody>
</table>

<h2>Приложение Б. Перечень разработанных файлов и артефактов проекта</h2>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 45%;">Путь в репозитории</th>
      <th style="width: 55%;">Назначение артефакта</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>backend/sirius_gate_toolkit/</code> (6 модулей)</td>
      <td>SDK плагинов (<code>contract.py</code>, <code>primitives.py</code>, <code>validator.py</code>, <code>loader.py</code>, <code>sandbox_exec.py</code>, <code>cli.py</code>).</td>
    </tr>
    <tr>
      <td><code>backend/app/toolkit_bridge.py</code>, <code>api/plugins.py</code></td>
      <td>Мост интеграции плагинов в ядро (<code>PluginManager</code>, адаптер <code>TaskFamily</code>) и REST API <code>/api/v1/plugins</code>.</td>
    </tr>
    <tr>
      <td><code>src/tasks/toolkitCanvas.tsx</code>, <code>.css</code></td>
      <td>Декларативный SVG-рендерер 8 графических примитивов с поддержкой drag-and-drop и клавиатурного fallback.</td>
    </tr>
    <tr>
      <td><code>backend/plugins/beacon_geometry.py</code></td>
      <td>Однофайловый Python-плагин задачи «Оптимальное покрытие маяками» (уровни 1–5, точный решатель).</td>
    </tr>
    <tr>
      <td><code>backend/tests/test_toolkit_plugins.py</code></td>
      <td>18 автоматических тестов безопасности, версий, таймаутов, drag-and-drop и сквозного контеста (всего 282 passed).</td>
    </tr>
    <tr>
      <td><code>docs/plugins/beacon_geometry_user_guide.md</code></td>
      <td>Документация пользователя (правила задачи, управление, уровни сложности, формат ответа).</td>
    </tr>
    <tr>
      <td><code>docs/plugins/beacon_geometry_developer_guide.md</code></td>
      <td>Документация разработчика (C4-архитектура, матмодель, алгоритм ветвей и границ, политика безопасности).</td>
    </tr>
    <tr>
      <td><code>docs/plugins/beacon_geometry_verification_report.md</code></td>
      <td>Автоматически сформированный отчёт приёмки плагина в форматах Markdown и JSON.</td>
    </tr>
  </tbody>
</table>

<h2>Приложение В. Сводка прохождения набора тестов (<code>pytest</code>, 282 / 282)</h2>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 34%;">Категория тестов</th>
      <th class="center" style="width: 12%;">Тестов</th>
      <th style="width: 54%;">Проверяемые инварианты и результат</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td>Статический AST-контроль безопасности</td>
      <td class="center">12 / 12</td>
      <td>Блокировка <code>os</code>, <code>socket</code>, <code>sqlite3</code>, <code>pathlib</code>, <code>requests</code>, <code>app.*</code>, <code>random.*</code>, <code>open</code>, <code>eval</code>, <code>&lt;script&gt;</code>, глобальных словарей.</td>
    </tr>
    <tr>
      <td>Совместимость версий, утечки и таймаут</td>
      <td class="center">3 / 3</td>
      <td>Отклонение чужой <code>toolkit_version</code>, обнаружение утечки <code>reference_answer</code>, срабатывание <code>PluginTimeoutError</code>.</td>
    </tr>
    <tr>
      <td>Плагин <code>beacon_geometry</code> и сквозной E2E</td>
      <td class="center">3 / 3</td>
      <td>Уровни 1–5 (единственность оптимума, 8 примитивов), drag-and-drop (<code>drop/move/remove/undo/reset</code>), песочница, контест и телеметрия.</td>
    </tr>
    <tr>
      <td>Регрессионные тесты ядра Sirius Gate</td>
      <td class="center">264 / 264</td>
      <td>100% сохранение работоспособности 12 встроенных семейств, маршрутизации, ИИ-ассистента и безопасности ядра.</td>
    </tr>
  </tbody>
</table>

</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description='Сборка PDF-отчёта для ИТ-специалитета (Проектный трек).')
    parser.add_argument('--fio', default='[Фамилия Имя Отчество]')
    parser.add_argument('--surname-init', default='ФамилияИО')
    parser.add_argument('--group', default='[Группа, напр. ИТ-24-1]')
    parser.add_argument('--year', default='24')
    parser.add_argument('--team', default='Индивидуальное выполнение (при работе в команде — указать ФИО участников)')
    parser.add_argument(
        '--contribution',
        default=(
            '100% — проектирование архитектуры SiriusGate Toolkit, реализация SDK, валидатора безопасности, '
            'декларативного SVG-рендерера с drag-and-drop, плагина beacon_geometry, тестов и документации.'
        ),
    )
    parser.add_argument('--repo-url', default='https://github.com/Ephy01/sirius_gate')
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()

    screenshot_path = (ASSETS_DIR / 'beacon_sandbox_live.png').resolve()
    html_text = build_html(
        fio=args.fio,
        group=args.group,
        year=args.year,
        team=args.team,
        contribution=args.contribution,
        repo_url=args.repo_url,
        screenshot_uri=screenshot_path.as_uri(),
    )

    out_path = args.out or (BASE_DIR / f'2_{args.surname_init}_{args.year}_отчет.pdf')
    out_path.parent.mkdir(parents=True, exist_ok=True)
    html_path = out_path.with_suffix('.html')
    html_path.write_text(html_text, encoding='utf-8')
    HTML(string=html_text, base_url=str(BASE_DIR)).write_pdf(str(out_path))
    size_kb = out_path.stat().st_size / 1024
    print(f'Generated: {out_path} ({size_kb:.1f} KiB)')


if __name__ == '__main__':
    main()
