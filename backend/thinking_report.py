"""Отчёт о ходе мысли по вопросам ассистенту: python thinking_report.py [путь к sirius_gate.db]."""

import sqlite3
import sys
from itertools import groupby
from pathlib import Path

from app.ai.local_guide import LABELS, classify

database = Path(sys.argv[1] if len(sys.argv) > 1 else 'sirius_gate.db')
if not database.is_file():
    sys.exit(f'База не найдена: {database}')

rows = sqlite3.connect(database).execute(
    'SELECT t.attempt_id, i.family, i.difficulty, t.task_instance_id, t.user_message, t.created_at '
    'FROM ai_turns t JOIN task_instances i ON i.id = t.task_instance_id '
    "WHERE t.provider != 'tripwire' ORDER BY t.attempt_id, t.task_instance_id, t.sequence"
).fetchall()

lines = ['# Ход мысли по вопросам ассистенту', '', 'Этапы определены по ключевым словам: это черновая разметка.', '']
for (attempt, family, level, _task), group in groupby(rows, key=lambda row: row[:4]):
    turns = list(group)
    stages = [LABELS[classify(row[4])] for row in turns]
    lines += [f'## Попытка {attempt[:8]} · {family}, уровень {level}', '', 'Путь: ' + ' → '.join(stages), '']
    lines += [f'- {row[5][11:19]} [{stage}] {" ".join(row[4].split())}' for row, stage in zip(turns, stages, strict=True)]
    lines.append('')
if not rows:
    lines.append('Вопросов ассистенту пока нет.')

Path('thinking_report.md').write_text('\n'.join(lines), encoding='utf-8')
print(f'Готово: thinking_report.md, вопросов: {len(rows)}')
