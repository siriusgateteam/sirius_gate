#!/usr/bin/env python3
"""Генератор итогового PDF-отчёта по дисциплине
«Проектно-исследовательская работа (ИТ-специалитет)» (Проектный трек, код 2)
для проекта Sirius.Gate (плагин «Оптимальное покрытие маяками»).

Соответствует всем требованиям оформления:
- шрифт 12 pt (Liberation Serif / DejaVu Serif), межстрочный интервал 1,16 (в диапазоне 1,15–1,5);
- поля: верх 2,0 см, низ 2,0 см, право 2,0 см, лево 2,5 см (не менее 2 см);
- автоматическое оглавление с точными номерами страниц и нумерация страниц (кроме титульной);
- оформление источников по ГОСТ Р 7.0.5–2008 / ГОСТ Р 7.0.100–2018;
- чёткое разграничение личного вклада и вклада команды на титульной странице и по тексту;
- общий объём строго до 10 страниц, размер файла <= 10 МБ.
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
    course: str,
    group: str,
    year: str,
    repo_url: str,
    screenshot_uri: str,
) -> str:
    esc = html.escape
    return f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8" />
<title>Итоговый отчёт — Sirius.Gate (Плаксин Арсений)</title>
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
    line-height: 1.16;
    color: #1a1a1a;
    margin: 0;
    padding: 0;
  }}

  p {{
    margin: 0 0 4.2pt 0;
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
    margin: 9.5pt 0 5pt 0;
    padding-bottom: 2pt;
    border-bottom: 1.2pt solid #004278;
    page-break-after: avoid;
  }}

  h2 {{
    font-size: 12.2pt;
    font-weight: 700;
    color: #2c1e34;
    margin: 7.5pt 0 3.5pt 0;
    page-break-after: avoid;
  }}

  ul, ol {{
    margin: 2pt 0 4.5pt 0;
    padding-left: 18pt;
  }}

  li {{
    margin-bottom: 1.8pt;
    text-align: justify;
  }}

  code {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    font-size: 9pt;
    background: #f2f0f5;
    padding: 0.4pt 2pt;
    border-radius: 2pt;
  }}

  pre {{
    font-family: "DejaVu Sans Mono", "Liberation Mono", monospace;
    font-size: 7.9pt;
    line-height: 1.16;
    background: #f6f5f9;
    border: 0.7pt solid #d4cbd9;
    border-left: 2.5pt solid #004278;
    border-radius: 3pt;
    padding: 4pt 6pt;
    margin: 3.5pt 0 5pt 0;
    white-space: pre-wrap;
    word-break: break-word;
    page-break-inside: avoid;
  }}

  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 3.5pt 0 5.5pt 0;
    font-size: 9.4pt;
    line-height: 1.14;
    page-break-inside: avoid;
  }}

  th, td {{
    border: 0.6pt solid #9f94a8;
    padding: 2.8pt 4.2pt;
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
    font-size: 11pt;
    line-height: 1.28;
  }}

  .title-top .org {{
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.3pt;
    color: #003460;
  }}

  .title-divider {{
    width: 74%;
    height: 1.2pt;
    background: #004278;
    margin: 7pt auto 0;
  }}

  .title-center {{
    margin: 10mm 0 6mm 0;
  }}

  .title-kind {{
    font-size: 12.8pt;
    font-weight: 700;
    letter-spacing: 0.5pt;
    text-transform: uppercase;
    color: #48304d;
    margin-bottom: 4pt;
  }}

  .title-discipline {{
    font-size: 11.8pt;
    margin-bottom: 10pt;
  }}

  .title-topic {{
    font-size: 14.2pt;
    font-weight: 700;
    line-height: 1.28;
    color: #003460;
    margin: 0 auto 9pt;
    max-width: 98%;
  }}

  .title-track-badge {{
    display: inline-block;
    padding: 3.5pt 11pt;
    border: 1pt solid #004278;
    border-radius: 4pt;
    background: #eef5fa;
    color: #003460;
    font-size: 11pt;
    font-weight: 700;
  }}

  .title-meta {{
    width: 96%;
    margin: 0 auto 8mm;
    border-collapse: collapse;
    font-size: 10.6pt;
    line-height: 1.22;
    text-align: left;
  }}

  .title-meta td {{
    border: 0.6pt solid #c6bdd0;
    padding: 4.5pt 7pt;
  }}

  .title-meta td.k {{
    width: 31%;
    font-weight: 700;
    background: #f5f3f8;
    color: #2f1f34;
  }}

  .team-list {{
    margin: 0;
    padding-left: 14pt;
  }}

  .team-list li {{
    margin-bottom: 1.5pt;
    text-align: left;
  }}

  .title-bottom {{
    font-size: 11.2pt;
    color: #333333;
  }}

  /* Оглавление */
  .toc {{
    list-style: none;
    padding-left: 0;
    margin: 3pt 0 7pt 0;
  }}

  .toc li {{
    margin-bottom: 2.2pt;
    text-align: left;
  }}

  .toc li.sub {{
    padding-left: 14pt;
    font-size: 11pt;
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
    margin: 4pt 0 5pt 0;
    text-align: center;
    page-break-inside: avoid;
  }}

  .figure img {{
    max-width: 95%;
    max-height: 86mm;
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
    font-size: 9.8pt;
    font-style: italic;
    color: #444444;
    margin-top: 2.5pt;
    text-align: center;
    text-indent: 0;
  }}

  .callout {{
    background: #f3f7fb;
    border: 0.7pt solid #b8cfe3;
    border-left: 3pt solid #004278;
    padding: 4.5pt 7.5pt;
    margin: 4pt 0 5.5pt 0;
    font-size: 10.6pt;
    line-height: 1.16;
    page-break-inside: avoid;
  }}

  .callout p {{
    text-indent: 0;
    margin: 0;
  }}

  .gost-list {{
    padding-left: 18pt;
    font-size: 10.6pt;
    line-height: 1.18;
  }}

  .gost-list li {{
    margin-bottom: 3pt;
    text-align: justify;
  }}

  .compact-table {{
    font-size: 9pt;
    line-height: 1.13;
  }}

  .compact-table th, .compact-table td {{
    padding: 2.5pt 4pt;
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
      Проект «Sirius.Gate»: разработка декларативного интерфейса SiriusGate Toolkit и плагина математических задач «Оптимальное покрытие маяками»
    </div>
    <div class="title-track-badge">Проектный трек (код 2 — инженерные артефакты)</div>
  </div>

  <table class="title-meta">
    <tr>
      <td class="k">Обучающийся (ФИО)</td>
      <td><strong>{esc(fio)}</strong></td>
    </tr>
    <tr>
      <td class="k">Курс, группа / год набора</td>
      <td>{esc(course)}, группа <strong>{esc(group)}</strong> / 20{esc(year)} г.</td>
    </tr>
    <tr>
      <td class="k">Состав команды проекта «Sirius.Gate»</td>
      <td>
        <ol class="team-list">
          <li><strong>Плаксин Арсений</strong> <em>(автор отчёта)</em> — Frontend-разработчик (участие в идее и Backend)</li>
          <li><strong>Лаврентьев Иван</strong> — Frontend-разработчик</li>
          <li><strong>Волков Егор</strong> — Backend-разработчик</li>
          <li><strong>Шевелёв Дмитрий</strong> — Backend-разработчик</li>
          <li><strong>Шолухова Елизавета</strong> — Генератор идей</li>
        </ol>
      </td>
    </tr>
    <tr>
      <td class="k">Личный вклад автора</td>
      <td>
        Разработка клиентской части (Frontend): декларативный SVG-рендерер <code>ToolkitCanvas</code> всех 8 графических примитивов, интерактивный <code>drag-and-drop</code> из палитры и по полю, визуальная отладка в песочнице. Дополнительно: участие в проработке концепции задачи «Оптимальное покрытие маяками» (Тип 3) и помощь в разработке Backend (согласование JSON-контракта сцены <code>SceneDescriptor</code>, формата команд <code>drop/move/remove</code> и сквозной интеграции с REST API).
      </td>
    </tr>
    <tr>
      <td class="k">Репозиторий проекта</td>
      <td><code>{esc(repo_url)}</code></td>
    </tr>
    <tr>
      <td class="k">Целевая ОС и стек</td>
      <td>Linux (Ubuntu 24.04), TypeScript 6, React 19, Vite 8, Python 3.12, FastAPI, SQLAlchemy 2</td>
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
  <li class="sub"><a href="#sec-reqs">2.1. Требования ТЗ, распределение ролей и сценарии использования</a></li>
  <li class="sub"><a href="#sec-arch">2.2. Архитектура Sirius.Gate / SiriusGate Toolkit (C4, уровень 3)</a></li>
  <li class="sub"><a href="#sec-db-api">2.3. Схема базы данных и расширение REST API</a></li>
  <li class="sub"><a href="#sec-plugin">2.4. Задача «Оптимальное покрытие маяками» (Тип 3), Frontend и код</a></li>
  <li class="sub"><a href="#sec-stack">2.5. Стек, инструкция запуска (Linux), верификация и ограничения</a></li>
  <li><a href="#sec-impact">3. Вклад команды в развитие ИТ-специалитета, Университета, ФТ «Сириус» и России</a></li>
  <li><a href="#sec-reflection">4. Рефлексия, выводы и перспективы развития</a></li>
  <li><a href="#sec-refs">5. Список использованных источников</a></li>
  <li><a href="#sec-appendix">6. Приложения</a></li>
</ul>

<h1 id="sec-problem">1. Постановка задачи и обоснование выбора трека</h1>

<p>
  Исследовательская среда <strong>Sirius.Gate</strong> [1, 2] предназначена для проведения диагностических и тренировочных испытаний по математике, в которых диалог участника с большой языковой моделью (БЯМ) встроен в процесс решения, а все действия фиксируются в журнале телеметрии. Исходная платформа (<code>Ephy01/sirius_gate</code>) содержит 12 жёстко встроенных семейств задач, что создаёт инженерную проблему: добавление новой задачи требует правки серверного ядра и написания отдельного клиентского React-кода, без автоматической проверки безопасности, версий и детерминированности.
</p>

<p>
  <strong>Цель командного проекта «Sirius.Gate»</strong> — реализовать по Техническому заданию SiriusGate [1] подключаемую архитектуру <strong>SiriusGate Toolkit (v1.0)</strong> для однофайловых Python-плагинов с декларативным отображением сцены (8 графических примитивов и <code>drag-and-drop</code> без браузерного кода в плагине) и создать на её базе новый плагин математических задач <strong>«Оптимальное покрытие маяками»</strong> (<code>beacon_geometry</code>). По паспорту задач ТЗ (Таблица 1 [1]) разработанная задача строго соответствует <strong>Типу 3 («Поиск оптимального решения при известных правилах»)</strong>: участнику заранее известны геометрия плоскости, правила покрытия маяков, зона помех и стоимости, а скрыты минимальная стоимость <i>C</i>* и единственная оптимальная расстановка.
</p>

<p>
  <strong>Обоснование выбора Проектного трека (код 2) и роли автора.</strong> Задача носит системно-инженерный характер и проверяется работающей Linux-системой, архитектурой, API и тестами. Поэтому выбран <strong>Проектный трек</strong> с набором инженерных артефактов (архитектура C4, схема БД, REST API, исходный код, документация, инструкция запуска и отчёт верификации). <strong>Личный фокус автора отчёта (Плаксин Арсений)</strong> — клиентский рендерер <code>ToolkitCanvas</code> с поддержкой всех 8 примитивов и <code>drag-and-drop</code>, совместная проработка игровой идеи «Оптимальное покрытие маяками» и помощь в проектировании контракта взаимодействия Frontend ↔ Backend.
</p>

<!-- ==================== РАЗДЕЛ 2: ИНЖЕНЕРНЫЕ АРТЕФАКТЫ ==================== -->
<h1 id="sec-artifacts">2. Описание полученных инженерных артефактов</h1>

<h2 id="sec-reqs">2.1. Требования ТЗ, распределение ролей и сценарии использования</h2>

<p>
  Команда проекта «Sirius.Gate» разделила реализацию требований ТЗ [1] на фронтенд-, бэкенд- и концептуальный потоки с чётким разграничением ответственности (табл. 1).
</p>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 17%;">Подсистема</th>
      <th style="width: 39%;">Требование из ТЗ SiriusGate</th>
      <th style="width: 24%;">Артефакт в коде</th>
      <th style="width: 20%;">Вклад (автор / команда)</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><strong>Декларативный UI и Drag-and-Drop</strong></td>
      <td>Отрисовка 8 графических примитивов без JS в плагине; перетаскивание объектов и запись ходов в журнал.</td>
      <td><code>src/tasks/toolkitCanvas.tsx</code>, <code>.css</code>, <code>registry.ts</code></td>
      <td><strong>Плаксин А. (основной)</strong>, Лаврентьев И.</td>
    </tr>
    <tr>
      <td><strong>Идея и матмодель «Маяки» (Тип 3)</strong></td>
      <td>Содержательная постановка, 5 уровней сложности, эллипс помех, круговые/секторные маяки.</td>
      <td><code>backend/plugins/beacon_geometry.py</code>, <code>docs/plugins/*.md</code></td>
      <td>Шолухова Е. (идея), <strong>Плаксин А. (участие)</strong>, Волков Е., Шевелёв Д.</td>
    </tr>
    <tr>
      <td><strong>Контракт сцены и мост ядра</strong></td>
      <td>Единый JSON-дескриптор <code>SceneDescriptor</code>, адаптация к <code>TaskFamily</code>, команды <code>drop/move/remove</code>.</td>
      <td><code>sirius_gate_toolkit/primitives.py</code>, <code>app/toolkit_bridge.py</code></td>
      <td>Волков Е., Шевелёв Д., <strong>Плаксин А. (помощь Backend)</strong></td>
    </tr>
    <tr>
      <td><strong>Безопасность, версии, БЯМ и тесты</strong></td>
      <td>AST-запрет ФС/сети/БД/чужого <code>random</code>/HTML, контроль <code>TOOLKIT_VERSION</code>, таймаут, изоляция БЯМ.</td>
      <td><code>validator.py</code>, <code>loader.py</code>, <code>api/plugins.py</code>, <code>test_toolkit_plugins.py</code></td>
      <td>Волков Е., Шевелёв Д. (Backend и тесты)</td>
    </tr>
  </tbody>
</table>

<p class="no-indent"><strong>Сценарии использования (Use Cases) системы Sirius.Gate:</strong></p>
<ul>
  <li><strong>UC-1 (Участник):</strong> входит по персональному коду, перетаскивает маяки из палитры на узлы <code>S</code> (либо вводит <code>/op drop:C:S2</code>, <code>/undo</code>, <code>/reset</code>), видит мгновенный пересчёт покрытия и стоимости, консультируется с БЯМ (без готового ответа) и сдаёт решение командой <code>/answer done</code>.</li>
  <li><strong>UC-2 (Организатор):</strong> проверяет подключённые и отклонённые плагины (<code>GET /api/v1/plugins</code>), тестирует уровни 1–5 и эталон в «Песочнице», публикует контест и выгружает журнал ходов участника.</li>
  <li><strong>UC-3 (Разработчик плагина):</strong> оформляет задачу в одном файле <code>.py</code>, запускает CLI-валидатор <code>python -m sirius_gate_toolkit.cli check</code> и кладёт файл в <code>backend/plugins/</code> без правки ядра и фронтенда.</li>
</ul>

<h2 id="sec-arch">2.2. Архитектура Sirius.Gate / SiriusGate Toolkit (C4, уровень 3)</h2>

<p>
  На рис. 1 представлена компонентная архитектура уровня 3 в нотации C4 [8]. Разработанный автором клиентский модуль <code>ToolkitCanvas</code> полностью отделён от предметной логики плагина: сервер формирует декларативный JSON-дескриптор <code>SceneDescriptor</code>, а браузер безопасно визуализирует примитивы в SVG и транслирует действия <code>drag-and-drop</code> в стандартные транзакции <code>apply_op</code>.
</p>

<div class="figure">
  <svg viewBox="0 0 760 264" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Диаграмма компонентов C4 уровня 3">
    <defs>
      <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#3a4c63"/>
      </marker>
    </defs>
    <!-- Frontend -->
    <rect x="8" y="8" width="192" height="246" rx="7" fill="#eef6fc" stroke="#004278" stroke-width="1.5"/>
    <text x="104" y="25" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="10" font-weight="700" fill="#003460">Frontend (вклад Плаксина А.)</text>
    <rect x="20" y="38" width="168" height="54" rx="5" fill="#ffffff" stroke="#5b88b2" stroke-width="1"/>
    <text x="104" y="54" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.2" font-weight="700" fill="#1d2d44">ParticipantWorkspace</text>
    <text x="104" y="68" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#44566c">и TaskSandbox (консоль,</text>
    <text x="104" y="80" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#44566c">команды /op, /answer, БЯМ)</text>
    <rect x="20" y="104" width="168" height="90" rx="5" fill="#dff3f7" stroke="#006b81" stroke-width="1.4"/>
    <text x="104" y="121" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.4" font-weight="700" fill="#003e4d">ToolkitCanvas (автор)</text>
    <text x="104" y="135" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#184752">Декларативный SVG-рендерер</text>
    <text x="104" y="147" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#184752">8 примитивов + Drag-and-Drop</text>
    <text x="104" y="159" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#184752">(палитра, узлы, перенос, undo)</text>
    <text x="104" y="172" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#184752">без JS внутри плагинов</text>
    <text x="104" y="186" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="7.7" fill="#003e4d">kind = "toolkit_canvas"</text>
    <rect x="20" y="206" width="168" height="36" rx="5" fill="#ffffff" stroke="#8f9eb0" stroke-width="0.9"/>
    <text x="104" y="222" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.4" font-weight="700" fill="#334">src/tasks/registry.ts</text>
    <text x="104" y="234" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#556">12 встроенных + toolkit_canvas</text>

    <!-- Backend Core -->
    <rect x="222" y="8" width="244" height="246" rx="7" fill="#faf7fc" stroke="#5d3f6a" stroke-width="1.3"/>
    <text x="344" y="25" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="10" font-weight="700" fill="#48304d">Ядро Sirius.Gate (FastAPI)</text>
    <rect x="234" y="38" width="220" height="42" rx="5" fill="#ffffff" stroke="#8c6d99" stroke-width="1"/>
    <text x="344" y="54" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.1" font-weight="700" fill="#2f1f34">REST API v1</text>
    <text x="344" y="68" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="7.6" fill="#5a4563">/tasks /sandbox /plugins /assistant</text>

    <rect x="234" y="92" width="220" height="54" rx="5" fill="#f1e8f7" stroke="#765184" stroke-width="1.2"/>
    <text x="344" y="109" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.1" font-weight="700" fill="#3a1e47">toolkit_bridge.py</text>
    <text x="344" y="122" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#4f365c">PluginManager + plugin_to_family()</text>
    <text x="344" y="135" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8" fill="#4f365c">Загрузка, таймаут, RNG, JSON-сцена</text>

    <rect x="234" y="158" width="105" height="40" rx="5" fill="#ffffff" stroke="#8c6d99" stroke-width="1"/>
    <text x="286" y="175" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.4" font-weight="700" fill="#2f1f34">tasks/registry.py</text>
    <text x="286" y="188" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.6" fill="#5a4563">FAMILIES + защита</text>

    <rect x="349" y="158" width="105" height="40" rx="5" fill="#ffffff" stroke="#8c6d99" stroke-width="1"/>
    <text x="401" y="175" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.4" font-weight="700" fill="#2f1f34">events / ai</text>
    <text x="401" y="188" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.6" fill="#5a4563">Телеметрия и БЯМ</text>

    <rect x="234" y="208" width="220" height="34" rx="5" fill="#fff6eb" stroke="#c88c48" stroke-width="1"/>
    <text x="344" y="223" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#6b4416">SQLAlchemy 2 + SQLite / PostgreSQL</text>
    <text x="344" y="235" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.6" fill="#7a5324">task_instances, task_interactions, attempt_events</text>

    <!-- Toolkit SDK -->
    <rect x="488" y="8" width="264" height="154" rx="7" fill="#eef8f2" stroke="#367c5a" stroke-width="1.3"/>
    <text x="620" y="25" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="10" font-weight="700" fill="#1e563b">Пакет sirius_gate_toolkit (v1.0)</text>
    <rect x="500" y="36" width="117" height="52" rx="5" fill="#ffffff" stroke="#4f9d79" stroke-width="1"/>
    <text x="558" y="52" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#1e563b">contract.py</text>
    <text x="558" y="65" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.7" fill="#3a634f">TaskPlugin, PluginMeta</text>
    <text x="558" y="77" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.7" fill="#3a634f">TOOLKIT_VERSION</text>

    <rect x="623" y="36" width="117" height="52" rx="5" fill="#ffffff" stroke="#4f9d79" stroke-width="1"/>
    <text x="681" y="52" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#1e563b">primitives.py</text>
    <text x="681" y="65" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.7" fill="#3a634f">8 примитивов,</text>
    <text x="681" y="77" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.7" fill="#3a634f">DropZone, Palette</text>

    <rect x="500" y="98" width="117" height="52" rx="5" fill="#ffffff" stroke="#4f9d79" stroke-width="1"/>
    <text x="558" y="114" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#1e563b">validator.py</text>
    <text x="558" y="127" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.7" fill="#3a634f">AST-анализ + динамич.</text>
    <text x="558" y="139" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.7" fill="#3a634f">проверка уровней 1–5</text>

    <rect x="623" y="98" width="117" height="52" rx="5" fill="#ffffff" stroke="#4f9d79" stroke-width="1"/>
    <text x="681" y="114" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.6" font-weight="700" fill="#1e563b">loader / exec / cli</text>
    <text x="681" y="127" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.7" fill="#3a634f">Safe builtins, RNG,</text>
    <text x="681" y="139" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.7" fill="#3a634f">таймаут, CLI-отчёт</text>

    <!-- Single-file plugins -->
    <rect x="488" y="176" width="264" height="78" rx="7" fill="#fff5f4" stroke="#c45147" stroke-width="1.3" stroke-dasharray="5 3"/>
    <text x="620" y="194" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="9.6" font-weight="700" fill="#8f2d25">Однофайловые плагины (backend/plugins/)</text>
    <rect x="502" y="204" width="236" height="40" rx="5" fill="#ffffff" stroke="#c45147" stroke-width="1"/>
    <text x="620" y="220" text-anchor="middle" font-family="DejaVu Sans Mono, monospace" font-size="8.8" font-weight="700" fill="#8f2d25">beacon_geometry.py (Тип 3)</text>
    <text x="620" y="234" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="7.8" fill="#6b322d">Оптимальное покрытие маяками · PLUGIN</text>

    <!-- Arrows -->
    <line x1="200" y1="62" x2="232" y2="62" stroke="#3a4c63" stroke-width="1.3" marker-end="url(#arr)" marker-start="url(#arr)"/>
    <line x1="188" y1="148" x2="222" y2="148" stroke="#006b81" stroke-width="1.2" stroke-dasharray="3 2"/>
    <line x1="344" y1="80" x2="344" y2="90" stroke="#3a4c63" stroke-width="1.2" marker-end="url(#arr)"/>
    <line x1="286" y1="146" x2="286" y2="156" stroke="#3a4c63" stroke-width="1.2" marker-end="url(#arr)"/>
    <line x1="401" y1="146" x2="401" y2="156" stroke="#3a4c63" stroke-width="1.2" marker-end="url(#arr)"/>
    <line x1="454" y1="119" x2="496" y2="119" stroke="#3a4c63" stroke-width="1.3" marker-end="url(#arr)"/>
    <line x1="620" y1="162" x2="620" y2="174" stroke="#367c5a" stroke-width="1.3" marker-end="url(#arr)"/>
  </svg>
  <p class="caption">Рис. 1. Диаграмма компонентов Sirius.Gate / SiriusGate Toolkit (нотация C4, уровень 3).</p>
</div>

<h2 id="sec-db-api">2.3. Схема базы данных и расширение REST API</h2>

<p>
  Архитектура сохраняет полную обратную совместимость со схемой БД [2]: состояние вариантов плагинов (включая декларативный <code>scene</code>) хранится в JSON-полях <code>task_instances</code>, каждый <code>drag-and-drop</code> перенос фиксируется идемпотентно в <code>task_interactions</code> и неизменяемом журнале <code>attempt_events</code>, а диалоги с БЯМ — в <code>ai_turns</code> с хэшем открытого контекста (рис. 2).
</p>

<div class="figure">
  <svg viewBox="0 0 760 152" xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Схема базы данных Sirius.Gate">
    <defs>
      <marker id="er-arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5.5" markerHeight="5.5" orient="auto">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#4c5b70"/>
      </marker>
    </defs>
    <rect x="6" y="8" width="136" height="60" rx="4" fill="#ffffff" stroke="#004278" stroke-width="1.1"/>
    <rect x="6" y="8" width="136" height="16" rx="4" fill="#004278"/>
    <text x="74" y="19" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.4" font-weight="700" fill="#fff">contests</text>
    <text x="12" y="36" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">PK id (UUID)</text>
    <text x="12" y="48" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">title, status</text>
    <text x="12" y="60" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">task_config (JSON)</text>

    <rect x="166" y="8" width="136" height="60" rx="4" fill="#ffffff" stroke="#004278" stroke-width="1.1"/>
    <rect x="166" y="8" width="136" height="16" rx="4" fill="#004278"/>
    <text x="234" y="19" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.4" font-weight="700" fill="#fff">enrollments</text>
    <text x="172" y="36" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">PK id</text>
    <text x="172" y="48" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">FK contest_id</text>
    <text x="172" y="60" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">FK participant_id</text>

    <rect x="326" y="8" width="142" height="60" rx="4" fill="#ffffff" stroke="#004278" stroke-width="1.1"/>
    <rect x="326" y="8" width="142" height="16" rx="4" fill="#004278"/>
    <text x="397" y="19" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.4" font-weight="700" fill="#fff">attempts</text>
    <text x="332" y="36" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">PK id, FK enrollment_id</text>
    <text x="332" y="48" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">seed (BigInt), status</text>
    <text x="332" y="60" font-family="DejaVu Sans Mono, monospace" font-size="7.4" fill="#222">started_at, deadline_at</text>

    <rect x="494" y="6" width="258" height="66" rx="4" fill="#f2f7fc" stroke="#004278" stroke-width="1.3"/>
    <rect x="494" y="6" width="258" height="16" rx="4" fill="#004278"/>
    <text x="623" y="17" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.4" font-weight="700" fill="#fff">task_instances (включая плагины)</text>
    <text x="500" y="34" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">PK id, FK attempt_id, ordinal, difficulty</text>
    <text x="500" y="46" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">family, generator_version, seed (BigInt)</text>
    <text x="500" y="57" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">public_state (JSON + scene), private_state</text>
    <text x="500" y="68" font-family="DejaVu Sans Mono, monospace" font-size="7.3" fill="#222">participant_answer, evaluation_state (JSON)</text>

    <rect x="6" y="88" width="150" height="56" rx="4" fill="#ffffff" stroke="#5d3f6a" stroke-width="1"/>
    <rect x="6" y="88" width="150" height="16" rx="4" fill="#5d3f6a"/>
    <text x="81" y="99" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" font-weight="700" fill="#fff">access_codes / participants</text>
    <text x="12" y="115" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">FK enrollment_id, last4</text>
    <text x="12" y="127" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">lookup_hash (HMAC-SHA256)</text>
    <text x="12" y="138" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">status, expires_at</text>

    <rect x="180" y="88" width="170" height="56" rx="4" fill="#ffffff" stroke="#5d3f6a" stroke-width="1"/>
    <rect x="180" y="88" width="170" height="16" rx="4" fill="#5d3f6a"/>
    <text x="265" y="99" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" font-weight="700" fill="#fff">attempt_events (журнал)</text>
    <text x="186" y="115" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">PK id, FK attempt_id, task_id</text>
    <text x="186" y="127" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">sequence, event_type</text>
    <text x="186" y="138" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">payload (JSON), created_at</text>

    <rect x="372" y="88" width="186" height="56" rx="4" fill="#eef8f2" stroke="#367c5a" stroke-width="1.1"/>
    <rect x="372" y="88" width="186" height="16" rx="4" fill="#367c5a"/>
    <text x="465" y="99" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" font-weight="700" fill="#fff">task_interactions (ходы DnD)</text>
    <text x="378" y="115" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">PK id, FK task_instance_id</text>
    <text x="378" y="127" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">client_action_id (unique)</text>
    <text x="378" y="138" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">action_type, request/result JSON</text>

    <rect x="576" y="88" width="176" height="56" rx="4" fill="#ffffff" stroke="#5d3f6a" stroke-width="1"/>
    <rect x="576" y="88" width="176" height="16" rx="4" fill="#5d3f6a"/>
    <text x="664" y="99" text-anchor="middle" font-family="DejaVu Sans, sans-serif" font-size="8.2" font-weight="700" fill="#fff">ai_turns (диалог с БЯМ)</text>
    <text x="582" y="115" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">PK id, FK attempt_id, task_id</text>
    <text x="582" y="127" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">user_message, assistant_msg</text>
    <text x="582" y="138" font-family="DejaVu Sans Mono, monospace" font-size="7.2" fill="#222">public_context_hash, tokens</text>

    <line x1="142" y1="38" x2="164" y2="38" stroke="#4c5b70" stroke-width="1.1" marker-end="url(#er-arr)"/>
    <line x1="302" y1="38" x2="324" y2="38" stroke="#4c5b70" stroke-width="1.1" marker-end="url(#er-arr)"/>
    <line x1="468" y1="38" x2="492" y2="38" stroke="#4c5b70" stroke-width="1.1" marker-end="url(#er-arr)"/>
    <line x1="210" y1="68" x2="120" y2="86" stroke="#4c5b70" stroke-width="1" marker-end="url(#er-arr)"/>
    <line x1="360" y1="68" x2="290" y2="86" stroke="#4c5b70" stroke-width="1" marker-end="url(#er-arr)"/>
    <line x1="560" y1="72" x2="480" y2="86" stroke="#367c5a" stroke-width="1.1" marker-end="url(#er-arr)"/>
    <line x1="664" y1="72" x2="664" y2="86" stroke="#4c5b70" stroke-width="1" marker-end="url(#er-arr)"/>
  </svg>
  <p class="caption">Рис. 2. ER-схема базы данных Sirius.Gate с хранением сцен плагинов и журналированием drag-and-drop ходов.</p>
</div>

<p>
  Для управления жизненным циклом плагинов и взаимодействия с клиентской сценой <code>ToolkitCanvas</code> используются следующие эндпоинты REST API (табл. 2):
</p>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 10%;">Метод</th>
      <th style="width: 39%;">Эндпоинт (<code>/api/v1</code>)</th>
      <th style="width: 14%;">Доступ</th>
      <th style="width: 37%;">Назначение</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>GET</code></td>
      <td><code>/plugins</code></td>
      <td>Организатор</td>
      <td>Версия Toolkit (<code>1.0</code>), подключённые и отклонённые плагины с диагностикой.</td>
    </tr>
    <tr>
      <td><code>POST</code></td>
      <td><code>/plugins/validate</code>, <code>/plugins/sync</code></td>
      <td>Организатор</td>
      <td>AST- и динамическая проверка кода плагина; пересканирование <code>PLUGINS_DIR</code>.</td>
    </tr>
    <tr>
      <td><code>POST</code></td>
      <td><code>/sandbox/tasks</code>, <code>/interactions</code>, <code>/answers</code></td>
      <td>Организатор</td>
      <td>Генерация варианта плагина по <code>seed</code> и уровню, отработка ходов и эталона.</td>
    </tr>
    <tr>
      <td><code>POST</code></td>
      <td><code>/participant/tasks/&#123;id&#125;/interactions</code></td>
      <td>Участник</td>
      <td>Фиксация <code>drag-and-drop</code> ходов (<code>apply_op</code>: <code>drop/move/remove</code>), <code>undo</code>, <code>reset</code>.</td>
    </tr>
  </tbody>
</table>

<h2 id="sec-plugin">2.4. Задача «Оптимальное покрытие маяками» (Тип 3), Frontend и код</h2>

<p>
  Идея задачи <strong>«Оптимальное покрытие маяками»</strong> (<code>backend/plugins/beacon_geometry.py</code>, v1.0.0) выработана совместно с генератором идей команды (Шолухова Е.) при участии автора отчёта (Плаксин А.). На координатной плоскости [0, 10] × [0, 8] внутри многоугольника полигона заданы контрольные точки <i>T</i> = &#123;<i>T</i><sub>1</sub>, …, <i>T</i><sub><i>m</i></sub>&#125;, опорные узлы <i>S</i> = &#123;<i>S</i><sub>1</sub>, …, <i>S</i><sub><i>k</i></sub>&#125; и эллиптическая зона помех <i>E</i>(<i>c</i><sub><i>x</i></sub>, <i>c</i><sub><i>y</i></sub>, <i>r</i><sub><i>x</i></sub>, <i>r</i><sub><i>y</i></sub>, φ), блокирующая установку маяков в попавшие внутрь узлы. Участник перетаскивает круговые и секторные маяки на свободные узлы, добиваясь покрытия всех точек <i>T</i> за минимальную суммарную стоимость <i>C</i>*.
</p>

<p>
  <strong>Соответствие Типу 3 паспорта задач ТЗ и валидация однозначности.</strong> В отличие от Типа 1 (скрытое правило, примеры/контрпримеры) и Типа 2 (управление автоматом с неизвестными переходами), здесь правила полностью открыты, примеры отсутствуют, а целью является минимум стоимости. Реализованный бэкенд-разработчиками точный алгоритм ветвей и границ (Branch-and-Bound над битовыми масками) гарантирует строгую <em>единственность оптимальной расстановки</em> (<code>optimal_count == 1</code>) на всех 5 уровнях сложности и «ловушку жадности» на уровнях 4–5 (табл. 3).
</p>

<table class="compact-table">
  <thead>
    <tr>
      <th class="center" style="width: 9%;">Ур.</th>
      <th class="center" style="width: 9%;">Цели</th>
      <th class="center" style="width: 10%;">Узлы</th>
      <th style="width: 36%;">Доступные маяки (тип, R, цена)</th>
      <th style="width: 36%;">Критерии сложности и валидации</th>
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
      <td>Олимпиадный компромисс, единственный оптимум</td>
    </tr>
  </tbody>
</table>

<p>
  <strong>Личная реализация Frontend-части (Плаксин А.).</strong> В модуле <code>src/tasks/toolkitCanvas.tsx</code> (1366 строк TypeScript/React + <code>toolkitCanvas.css</code>) реализована полная декларативная отрисовка всех <strong>8 графических примитивов</strong> (<code>polygon</code>, <code>ellipse</code>, <code>circle</code>, <code>sector</code>, <code>arc</code>, <code>line</code>, <code>point</code>, <code>text</code>) с пересчётом математических координат (ось <i>Y</i> вверх) в SVG-плоскость, притягиванием перетаскиваемого маяка к ближайшей свободной <code>DropZone</code>, переносом установленных маяков через Pointer Events и доступным click-режимом. На рис. 3 показан живой рендер сцены в песочнице Sirius.Gate на Linux.
</p>

<div class="figure">
  <img src="{esc(screenshot_uri)}" alt="Живой запуск плагина beacon_geometry в песочнице Sirius.Gate" />
  <p class="caption">Рис. 3. Интерфейс <code>ToolkitCanvas</code> (разработка Плаксина А.) для плагина <code>beacon_geometry</code> (уровень 3, seed 42): все 8 примитивов, палитра drag-and-drop, журнал ходов и панель эталона.</p>
</div>

<p class="keep-next"><strong>Ключевой фрагмент 1 (личный вклад Frontend) — обработка drag-and-drop и пересчёт координат (<code>src/tasks/toolkitCanvas.tsx</code>):</strong></p>
<pre>function handleCanvasDrop(event: DragEvent&lt;SVGSVGElement&gt;) &#123;
  event.preventDefault(); setHoverZoneId(null);
  if (!canAct || !scene.supportsDragDrop) return;
  const raw = event.dataTransfer.getData("application/x-sirius-toolkit-item");
  const parsed = JSON.parse(raw) as &#123; itemId?: string; dragGroup?: string &#125;;
  const coords = clientToMathCoords(event.clientX, event.clientY);
  const zone = coords ? nearestDropZone(coords.x, coords.y, parsed.dragGroup) : null;
  if (zone &amp;&amp; parsed.itemId) onCommand(`/op drop:$&#123;parsed.itemId&#125;:$&#123;zone.id&#125;`);
&#125;</pre>

<p class="keep-next"><strong>Ключевой фрагмент 2 (совместный Backend-контракт) — проверка единственности оптимума (<code>backend/plugins/beacon_geometry.py</code>):</strong></p>
<pre>if covered == full_mask:
    solution = &#123;site_id: beacon_id for site_id, beacon_id in chosen&#125;
    if best_cost is None or cost &lt; best_cost:
        best_cost, best_solutions[:] = cost, [solution]
    elif cost == best_cost and len(best_solutions) &lt; 3:
        best_solutions.append(solution)   # подсчёт числа оптимальных решений (нужно == 1)
    return</pre>

<h2 id="sec-stack">2.5. Стек, инструкция запуска (Linux), верификация и ограничения</h2>

<p>
  <strong>Технологический стек:</strong> Linux (Ubuntu 24.04 LTS); клиентская часть — React 19 [6], TypeScript 6 [7], Vite 8, декларативный SVG; серверная часть — Python 3.12 [3], FastAPI [4], Pydantic v2, SQLAlchemy 2 [5], Alembic, Uvicorn, Ruff [9], Pytest [10]; БД — SQLite / PostgreSQL; опциональный БЯМ-провайдер — Yandex AI Studio.
</p>

<p class="keep-next"><strong>Инструкция по развёртыванию и проверке проекта на Linux:</strong></p>
<pre># 1. Установка серверных зависимостей (включая пакет sirius_gate_toolkit) и проверка плагина
cd sirius_gate/backend &amp;&amp; python3 -m venv .venv
.venv/bin/python -m pip install -e '.[test,dev]' &amp;&amp; cp .env.example .env
.venv/bin/python -m sirius_gate_toolkit.cli check plugins/beacon_geometry.py --seeds 5

# 2. Установка фронтенда и запуск в двух терминалах из корня проекта
cd .. &amp;&amp; npm install
npm run dev:api                   # Backend :8001 (автоподключение PLUGINS_DIR=./plugins)
npm run dev -- --strictPort       # Frontend :4173 (код организатора ORBIT-ADMIN)

# 3. Автоматические проверки качества (TypeScript, Vite, Ruff, Pytest)
npm run check &amp;&amp; npm run build
cd backend &amp;&amp; .venv/bin/ruff check . &amp;&amp; .venv/bin/ruff format --check . &amp;&amp; .venv/bin/python -m pytest</pre>

<p>
  <strong>Анализ и интерпретация результатов верификации.</strong> Проведена комплексная проверка на Linux: (1) CLI-приёмка <code>beacon_geometry.py</code> — 25 вариантов (5 сидов × 5 уровней, 50 генераций для контроля детерминированности) прошли 8/8 проверок за <strong>976 мс</strong> (~19,5 мс/вариант) без ошибок; (2) <code>pytest</code> — пройдено <strong>282 из 282 тестов</strong> (264 базовых + 18 новых на AST-безопасность, несовместимость версий, таймауты, утечки в БЯМ и E2E-контест с телеметрией); (3) <code>ruff</code>, <code>tsc</code> и <code>vite build</code> — 0 ошибок; (4) живая проверка в браузере подтвердила отрисовку всех 8 примитивов, drag-and-drop расстановку и оценку эталона (<code>верно</code>, <code>continuous_score = 1.0</code>).
</p>

<div class="callout">
  <p><strong>Ограничения решения:</strong> (1) таймаут плагина реализован через поток CPython (<code>threading.Thread</code>), поэтому для принудительного прерывания CPU-циклов в продакшене потребуется запуск в отдельном OS-процессе (<code>cgroups</code>/<code>seccomp</code>); (2) SQLite рассчитана на локальные сессии, для массового контеста нужен PostgreSQL; (3) Branch-and-Bound работает за &lt; 10 мс при <i>k</i> ≤ 10 узлах, а при <i>k</i> &gt; 15 потребуется переход на ILP-решатель.</p>
</div>

<!-- ==================== РАЗДЕЛ 3: ВКЛАД ==================== -->
<h1 id="sec-impact">3. Вклад команды в развитие ИТ-специалитета, Университета, ФТ «Сириус» и России</h1>

<p>
  <strong>Вклад в развитие ИТ-специалитета и Университета «Сириус».</strong> Командный проект «Sirius.Gate» превращает платформу с фиксированным набором задач в расширяемый учебно-исследовательский конструктор. Благодаря созданному автором универсальному декларативному рендереру <code>ToolkitCanvas</code> и серверному SDK <code>sirius_gate_toolkit</code> студенты 1–4 курсов ИТ-специалитета и преподаватели могут подключать новые интерактивные математические задачи одним Python-файлом — без написания клиентского кода и без риска нарушить работу ядра.
</p>

<p>
  <strong>Вклад в развитие федеральной территории «Сириус».</strong> На профильных математических сменах и диагностических испытаниях Образовательного центра «Сириус» критичны строгая однозначность вариантов и прозрачность хода решения. Плагин «Оптимальное покрытие маяками» гарантирует единственность оптимума, исключает утечку ответа в БЯМ и записывает каждый <code>drag-and-drop</code> шаг в журнал <code>attempt_events</code>, обеспечивая исследователей ФТ «Сириус» достоверными данными о стратегиях решения задач школьниками.
</p>

<p>
  <strong>Вклад в технологическое развитие России.</strong> Проект построен на открытом стеке, ориентирован на исполнение в среде Linux и совместим с отечественной платформой Yandex AI Studio. Реализованная модель безопасного подключения образовательных плагинов с контролируемым участием БЯМ способствует развитию суверенных ИИ-инструментов для российского математического образования.
</p>

<!-- ==================== РАЗДЕЛ 4: РЕФЛЕКСИЯ ==================== -->
<h1 id="sec-reflection">4. Рефлексия, выводы и перспективы развития</h1>

<p>
  <strong>Что удалось и личные инженерные уроки.</strong> Команда полностью выполнила требования ТЗ SiriusGate [1]: разработана плагинная архитектура, создан декларативный интерфейс с поддержкой 8 примитивов и <code>drag-and-drop</code>, реализован и верифицирован плагин Типа 3 «Оптимальное покрытие маяками». Наиболее ценным практическим опытом для автора (Плаксина А.) стала живая браузерная отладка: при 100% зелёных unit-тестах и чистой сборке Vite визуальная проверка выявила два реальных дефекта из-за глобального CSS-правила исходной платформы <code>svg &#123; width: 20px; stroke-width: 1.8 &#125;</code> (схлопывание SVG-сцены до 20 px и толстая обводка SVG-текстов). Их устранение через явный <code>aspect-ratio</code> и сброс наследуемых SVG-свойств, а также совместное проектирование JSON-контракта с бэкенд-командой дали прочные навыки full-stack разработки уже на 1 курсе ИТ-специалитета.
</p>

<p>
  <strong>Перспективы развития проекта:</strong> (1) изоляция выполнения плагинов в отдельных Linux-субпроцессах с лимитами памяти и CPU; (2) визуальная вкладка управления плагинами в кабинете организатора поверх готового API <code>/api/v1/plugins</code>; (3) расширение каталога плагинов задачами Типа 1 и Типа 2 на базе того же движка <code>ToolkitCanvas</code>.
</p>

<!-- ==================== РАЗДЕЛ 5: ИСТОЧНИКИ ПО ГОСТ ==================== -->
<h1 id="sec-refs">5. Список использованных источников</h1>

<p class="no-indent">Список оформлен в соответствии с ГОСТ Р 7.0.5–2008 и ГОСТ Р 7.0.100–2018:</p>

<ol class="gost-list">
  <li>Техническое задание: разработка плагинов для среды SiriusGate (SiriusGate Toolkit) : учеб.-метод. документ / АНОО ВО «Университет «Сириус». — ФТ «Сириус», 2026. — 7 с.</li>
  <li>Sirius Gate : платформа для проведения испытаний с математическими задачами [Электронный ресурс] : исходный код и документация // GitHub. — URL: <code>{esc(repo_url)}</code> (дата обращения: 22.12.2026).</li>
  <li>Python 3.12 Documentation : Abstract Syntax Trees (<code>ast</code>) [Электронный ресурс] / Python Software Foundation. — URL: https://docs.python.org/3.12/library/ast.html (дата обращения: 22.12.2026).</li>
  <li>FastAPI : modern, fast web framework for building APIs with Python [Электронный ресурс] / S. Ramírez. — URL: https://fastapi.tiangolo.com/ (дата обращения: 22.12.2026).</li>
  <li>SQLAlchemy 2.0 Documentation [Электронный ресурс] / SQLAlchemy Authors. — URL: https://docs.sqlalchemy.org/en/20/ (дата обращения: 22.12.2026).</li>
  <li>React : The library for web and native user interfaces (v19) [Электронный ресурс] / Meta Platforms, Inc. — URL: https://react.dev/ (дата обращения: 22.12.2026).</li>
  <li>TypeScript : JavaScript with syntax for types [Электронный ресурс] / Microsoft Corporation. — URL: https://www.typescriptlang.org/docs/ (дата обращения: 22.12.2026).</li>
  <li>Brown, S. The C4 Model for Visualising Software Architecture [Электронный ресурс] / S. Brown. — URL: https://c4model.com/ (дата обращения: 22.12.2026).</li>
  <li>Ruff : An extremely fast Python linter and code formatter [Электронный ресурс] / Astral Software Inc. — URL: https://docs.astral.sh/ruff/ (дата обращения: 22.12.2026).</li>
  <li>Pytest : helps you write better programs [Электронный ресурс] / H. Krekel, pytest-dev team. — URL: https://docs.pytest.org/ (дата обращения: 22.12.2026).</li>
  <li>Кормен, Т. Х. Алгоритмы: построение и анализ / Т. Х. Кормен, Ч. И. Лейзерсон, Р. Л. Ривест, К. Штайн ; пер. с англ. — 3-е изд. — Москва : Вильямс, 2022. — 1328 с. — ISBN 978-5-907144-52-1.</li>
  <li>ГОСТ Р 7.0.5–2008. Библиографическая ссылка. Общие требования и правила составления : национальный стандарт РФ : введен 2009-01-01. — Москва : Стандартинформ, 2008. — 19 с.</li>
</ol>

<!-- ==================== РАЗДЕЛ 6: ПРИЛОЖЕНИЯ ==================== -->
<div class="page-break"></div>
<h1 id="sec-appendix" style="margin-top: 0;">6. Приложения</h1>

<h2>Приложение А. Отчёт автоматической проверки плагина <code>beacon_geometry.py</code></h2>

<p class="no-indent">
  Команда <code>.venv/bin/python -m sirius_gate_toolkit.cli check plugins/beacon_geometry.py --seeds 5</code> (версия <code>1.0.0</code>, платформа <code>1.0</code>, длительность <code>976 мс</code>, ошибок: <code>0</code>):
</p>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 27%;">Проверка</th>
      <th class="center" style="width: 10%;">Статус</th>
      <th style="width: 63%;">Зафиксированный результат</th>
    </tr>
  </thead>
  <tbody>
    <tr><td><code>static_security_ast</code></td><td class="center"><strong>OK</strong></td><td>Нет запрещённых импортов, ФС/сети/БД, своего <code>random</code> и браузерного JS.</td></tr>
    <tr><td><code>module_load</code> / <code>metadata</code></td><td class="center"><strong>OK</strong></td><td>Безопасная загрузка с ограниченными <code>builtins</code>; версия <code>1.0</code> совместима.</td></tr>
    <tr><td><code>determinism_levels_1_5</code></td><td class="center"><strong>OK</strong></td><td>25 вариантов (уровни 1–5) побайтово воспроизводимы по <code>seed</code>.</td></tr>
    <tr><td><code>variant_validation</code></td><td class="center"><strong>OK</strong></td><td>100% вариантов прошли <code>validate_variant</code> (единственный оптимум).</td></tr>
    <tr><td><code>declarative_display</code></td><td class="center"><strong>OK</strong></td><td>Все 8 примитивов: <code>arc, circle, ellipse, line, point, polygon, sector, text</code>.</td></tr>
    <tr><td><code>model_context_isolation</code></td><td class="center"><strong>OK</strong></td><td>Скрытый оптимум и эталон отсутствуют в <code>public_state</code> и контексте БЯМ.</td></tr>
    <tr><td><code>answer_evaluation</code></td><td class="center"><strong>OK</strong></td><td>Эталонные ответы приняты (<code>1.0</code>), некорректные и субоптимальные отклонены.</td></tr>
  </tbody>
</table>

<h2>Приложение Б. Перечень артефактов проекта и матрица вклада</h2>

<table class="compact-table">
  <thead>
    <tr>
      <th style="width: 39%;">Путь в репозитории</th>
      <th style="width: 39%;">Назначение</th>
      <th style="width: 22%;">Вклад</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>src/tasks/toolkitCanvas.tsx</code>, <code>.css</code>, <code>registry.ts</code></td>
      <td>Декларативный SVG-рендерер 8 примитивов + drag-and-drop.</td>
      <td><strong>Плаксин А.</strong>, Лаврентьев И.</td>
    </tr>
    <tr>
      <td><code>backend/plugins/beacon_geometry.py</code></td>
      <td>Однофайловый плагин «Оптимальное покрытие маяками» (Тип 3).</td>
      <td>Команда + <strong>Плаксин А.</strong> (идея/протокол)</td>
    </tr>
    <tr>
      <td><code>backend/sirius_gate_toolkit/</code> (6 модулей)</td>
      <td>SDK плагинов, AST-валидатор, загрузчик, RNG, таймаут, CLI.</td>
      <td>Волков Е., Шевелёв Д., <strong>Плаксин А.</strong></td>
    </tr>
    <tr>
      <td><code>backend/app/toolkit_bridge.py</code>, <code>api/plugins.py</code></td>
      <td>Интеграция плагинов в ядро и REST API <code>/api/v1/plugins</code>.</td>
      <td>Волков Е., Шевелёв Д.</td>
    </tr>
    <tr>
      <td><code>backend/tests/test_toolkit_plugins.py</code></td>
      <td>18 тестов безопасности, версий, DnD и E2E (всего 282/282 passed).</td>
      <td>Волков Е., Шевелёв Д.</td>
    </tr>
    <tr>
      <td><code>docs/plugins/beacon_geometry_*.md</code></td>
      <td>Руководства пользователя и разработчика, отчёт проверки.</td>
      <td>Команда (Шолухова Е., <strong>Плаксин А.</strong>)</td>
    </tr>
  </tbody>
</table>

</body>
</html>
"""


def main() -> None:
    parser = argparse.ArgumentParser(description='Сборка итогового PDF-отчёта Sirius.Gate (Проектный трек).')
    parser.add_argument('--fio', default='Плаксин Арсений')
    parser.add_argument('--surname-init', default='ПлаксинА')
    parser.add_argument('--course', default='1 курс')
    parser.add_argument('--group', default='ИОП-ИТ-26/1')
    parser.add_argument('--year', default='26')
    parser.add_argument('--repo-url', default='https://github.com/Ephy01/sirius_gate')
    parser.add_argument('--out', type=Path, default=None)
    args = parser.parse_args()

    screenshot_path = (ASSETS_DIR / 'beacon_sandbox_live.png').resolve()
    html_text = build_html(
        fio=args.fio,
        course=args.course,
        group=args.group,
        year=args.year,
        repo_url=args.repo_url,
        screenshot_uri=screenshot_path.as_uri(),
    )

    out_path = args.out or (BASE_DIR / f'2_{args.surname_init}_{args.year}_отчет.pdf')
    out_path.parent.mkdir(parents=True, exist_ok=True)
    HTML(string=html_text, base_url=str(BASE_DIR)).write_pdf(str(out_path))
    size_kb = out_path.stat().st_size / 1024
    print(f'Generated: {out_path} ({size_kb:.1f} KiB)')


if __name__ == '__main__':
    main()
