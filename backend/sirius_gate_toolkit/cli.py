"""CLI-утилита автоматической проверки плагинов SiriusGate Toolkit.

Использование:
    python -m sirius_gate_toolkit.cli check backend/plugins/beacon_geometry.py
    python -m sirius_gate_toolkit.cli check backend/plugins/beacon_geometry.py --report report.md
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .bundled import is_bundled
from .process_runner import MAX_SOURCE, load_process_plugin


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog='sirius-gate-toolkit',
        description='Автоматическая проверка плагинов SiriusGate Toolkit перед подключением.',
    )
    sub = parser.add_subparsers(dest='command', required=True)

    check_parser = sub.add_parser('check', help='Проверить однофайловый плагин Python')
    check_parser.add_argument('plugin_file', type=Path, help='Путь к .py-файлу плагина')
    check_parser.add_argument('--seeds', type=int, default=3, help='Число вариантов на каждый уровень (1..5)')
    check_parser.add_argument('--timeout', type=float, default=2.0, help='Таймаут вызова функции плагина (с)')
    check_parser.add_argument('--report', type=Path, default=None, help='Сохранить отчёт в Markdown')
    check_parser.add_argument('--json-out', type=Path, default=None, help='Сохранить отчёт в JSON')

    args = parser.parse_args(argv)
    if args.command == 'check':
        if not 0.1 <= args.timeout <= 30 or not 1 <= args.seeds <= 100:
            parser.error('Invalid timeout or seed count')
        if args.plugin_file.is_symlink() or not args.plugin_file.is_file():
            parser.error('Expected a regular plugin file')
        with args.plugin_file.open('rb') as stream:
            data = stream.read(MAX_SOURCE + 1)
        if len(data) > MAX_SOURCE:
            parser.error('Plugin source exceeds the size limit')
        source = data.decode('utf-8')
        name = args.plugin_file.name
        _, report = load_process_plugin(
            source, name, args.timeout, isolated=not is_bundled(source, name), seeds=args.seeds
        )
        markdown = report.to_markdown()
        print(markdown)
        if args.report is not None:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(markdown, encoding='utf-8')
        if args.json_out is not None:
            args.json_out.parent.mkdir(parents=True, exist_ok=True)
            args.json_out.write_text(
                json.dumps(report.to_dict(), ensure_ascii=False, indent=2), encoding='utf-8'
            )
        return 0 if report.passed else 1
    return 2


if __name__ == '__main__':
    sys.exit(main())
