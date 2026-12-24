"""Автоматическая статическая и динамическая проверка плагина перед подключением.

Проверяет все ограничения безопасности и контракта из ТЗ SiriusGate Toolkit:
- только стандартная библиотека Python (без модулей ФС/сети/БД/процессов) и sirius_gate_toolkit;
- отсутствие собственных генераторов случайных чисел (разрешён только rng от ядра);
- отсутствие доступа к файлам, сети, базе данных, другим плагинам и коду ядра;
- отсутствие мутабельного глобального состояния между вызовами;
- отсутствие браузерного кода (HTML/JS);
- наличие и совместимость метаданных (имя, версия, автор, описание, версия toolkit);
- детерминированность, прохождение validate_variant на уровнях 1..5, отсутствие утечки
  скрытых параметров в public_state и get_model_context, корректность проверки ответов.
"""

from __future__ import annotations

import ast
import copy
import json
import re
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from .contract import (
    MAX_DIFFICULTY,
    MIN_DIFFICULTY,
    TOOLKIT_VERSION,
    AnswerCheckResult,
    GeneratedVariant,
    PluginMeta,
    TaskPlugin,
    VariantValidation,
)
from .primitives import ALLOWED_PRIMITIVE_TYPES, SceneDescriptor
from .sandbox_exec import DEFAULT_PLUGIN_TIMEOUT_SECONDS, make_rng, run_with_timeout

ALLOWED_CUSTOM_PACKAGES = frozenset({'sirius_gate_toolkit'})

# Модули стандартной библиотеки, запрещённые политикой безопасности плагинов.
FORBIDDEN_STDLIB_MODULES = frozenset(
    {
        'asyncio',
        'builtins',
        'cgi',
        'cgitb',
        'concurrent',
        'ctypes',
        'curses',
        'dbm',
        'ensurepip',
        'fcntl',
        'filecmp',
        'fileinput',
        'ftplib',
        'gc',
        'glob',
        'grp',
        'http',
        'imaplib',
        'importlib',
        'inspect',
        'io',
        'linecache',
        'logging',
        'marshal',
        'mmap',
        'multiprocessing',
        'netrc',
        'nntplib',
        'os',
        'pathlib',
        'pdb',
        'pickle',
        'pip',
        'pkgutil',
        'platform',
        'poplib',
        'posix',
        'pty',
        'pwd',
        'pydoc',
        'resource',
        'runpy',
        'secrets',
        'selectors',
        'shelve',
        'shutil',
        'signal',
        'site',
        'smtplib',
        'socket',
        'socketserver',
        'sqlite3',
        'ssl',
        'stat',
        'subprocess',
        'sys',
        'sysconfig',
        'tarfile',
        'telnetlib',
        'tempfile',
        'termios',
        'threading',
        'tkinter',
        'tty',
        'urllib',
        'venv',
        'webbrowser',
        'winreg',
        'wsgiref',
        'xmlrpc',
        'zipfile',
        'zipimport',
    }
)

FORBIDDEN_BUILTINS = frozenset(
    {
        '__import__',
        'breakpoint',
        'compile',
        'delattr',
        'eval',
        'exec',
        'globals',
        'input',
        'locals',
        'open',
        'setattr',
        'vars',
    }
)

# Вызовы глобального модуля random запрещены: случайные числа берутся только из аргумента rng.
FORBIDDEN_RANDOM_CALLS = frozenset(
    {
        'Random',
        'SystemRandom',
        'betavariate',
        'binomialvariate',
        'choice',
        'choices',
        'expovariate',
        'gammavariate',
        'gauss',
        'getrandbits',
        'getstate',
        'lognormvariate',
        'normalvariate',
        'paretovariate',
        'randbytes',
        'randint',
        'random',
        'randrange',
        'sample',
        'seed',
        'setstate',
        'shuffle',
        'triangular',
        'uniform',
        'vonmisesvariate',
        'weibullvariate',
    }
)

BROWSER_CODE_PATTERNS = (
    re.compile(r'<\s*script\b', re.IGNORECASE),
    re.compile(r'\bjavascript\s*:', re.IGNORECASE),
    re.compile(r'\bon(?:click|load|error|mouseover|drag\w*)\s*=', re.IGNORECASE),
    re.compile(r'\b(?:window|document)\.(?:getElementById|querySelector|createElement|location|cookie)'),
)

NAME_PATTERN = re.compile(r'^[a-z][a-z0-9_]{2,47}$')
SEMVER_PATTERN = re.compile(r'^\d+\.\d+(?:\.\d+)?(?:-[0-9A-Za-z.-]+)?$')


@dataclass(frozen=True)
class ValidationIssue:
    severity: str  # 'error' | 'warning'
    code: str
    message: str
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {'severity': self.severity, 'code': self.code, 'message': self.message, 'line': self.line}


@dataclass
class PluginValidationReport:
    source_name: str
    passed: bool
    plugin_name: str | None = None
    plugin_version: str | None = None
    plugin_author: str | None = None
    toolkit_version: str | None = None
    platform_toolkit_version: str = TOOLKIT_VERSION
    issues: list[ValidationIssue] = field(default_factory=list)
    checks: dict[str, Any] = field(default_factory=dict)
    duration_ms: int = 0

    @property
    def errors(self) -> list[ValidationIssue]:
        return [item for item in self.issues if item.severity == 'error']

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [item for item in self.issues if item.severity == 'warning']

    def to_dict(self) -> dict[str, Any]:
        return {
            'source_name': self.source_name,
            'passed': self.passed,
            'plugin_name': self.plugin_name,
            'plugin_version': self.plugin_version,
            'plugin_author': self.plugin_author,
            'toolkit_version': self.toolkit_version,
            'platform_toolkit_version': self.platform_toolkit_version,
            'error_count': len(self.errors),
            'warning_count': len(self.warnings),
            'issues': [item.to_dict() for item in self.issues],
            'checks': self.checks,
            'duration_ms': self.duration_ms,
        }

    def to_markdown(self) -> str:
        verdict = 'ПРОЙДЕНА' if self.passed else 'НЕ ПРОЙДЕНА'
        lines = [
            f'# Отчёт автоматической проверки плагина `{self.plugin_name or self.source_name}`',
            '',
            f'- **Статус:** {verdict}',
            f'- **Файл:** `{self.source_name}`',
            f'- **Версия плагина:** `{self.plugin_version or "—"}`',
            f'- **Автор:** {self.plugin_author or "—"}',
            f'- **Целевая версия SiriusGate Toolkit:** `{self.toolkit_version or "—"}` '
            f'(платформа: `{self.platform_toolkit_version}`)',
            f'- **Длительность проверки:** {self.duration_ms} мс',
            f'- **Ошибок:** {len(self.errors)}, **предупреждений:** {len(self.warnings)}',
            '',
            '## Результаты проверок',
            '',
            '| Проверка | Статус | Подробности |',
            '| :--- | :---: | :--- |',
        ]
        for key, value in self.checks.items():
            ok = value.get('passed') is True if isinstance(value, dict) else bool(value)
            detail = value.get('detail', '') if isinstance(value, dict) else str(value)
            lines.append(f'| `{key}` | {"OK" if ok else "FAIL"} | {detail} |')
        if self.issues:
            lines.extend(['', '## Замечания и ошибки', ''])
            for issue in self.issues:
                loc = f' (строка {issue.line})' if issue.line is not None else ''
                lines.append(f'- **[{issue.severity.upper()}:{issue.code}]**{loc} {issue.message}')
        else:
            lines.extend(['', 'Замечаний и нарушений безопасности не обнаружено.'])
        lines.append('')
        return '\n'.join(lines)


def _is_constant_expr(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant):
        return True
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub, ast.Not, ast.Invert)):
        return _is_constant_expr(node.operand)
    if isinstance(node, ast.Tuple):
        return all(_is_constant_expr(item) for item in node.elts)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'frozenset':
        return all(_is_constant_expr(arg) for arg in node.args)
    return False


def _is_mutable_literal(node: ast.AST) -> bool:
    return isinstance(node, (ast.List, ast.Dict, ast.Set, ast.ListComp, ast.DictComp, ast.SetComp))


def check_plugin_source_static(source: str, *, source_name: str = '<plugin>') -> list[ValidationIssue]:
    """Статический AST-анализ однофайлового плагина без исполнения его кода."""
    issues: list[ValidationIssue] = []
    try:
        tree = ast.parse(source, filename=source_name)
    except SyntaxError as error:
        return [
            ValidationIssue(
                severity='error',
                code='SYNTAX_ERROR',
                message=f'Синтаксическая ошибка Python: {error.msg}',
                line=error.lineno,
            )
        ]

    stdlib_names = getattr(sys, 'stdlib_module_names', frozenset())
    random_aliases: set[str] = set()
    imported_random_funcs: set[str] = set()

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split('.')[0]
                if root == 'random':
                    random_aliases.add(alias.asname or 'random')
                _validate_import_root(root, node.lineno, stdlib_names, issues)
        elif isinstance(node, ast.ImportFrom):
            if node.level and node.level > 0:
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='RELATIVE_IMPORT_FORBIDDEN',
                        message='Относительные импорты запрещены: плагин должен быть самодостаточным файлом.',
                        line=node.lineno,
                    )
                )
                continue
            module_name = node.module or ''
            root = module_name.split('.')[0]
            _validate_import_root(root, node.lineno, stdlib_names, issues)
            if root == 'random':
                for alias in node.names:
                    if alias.name == '*':
                        issues.append(
                            ValidationIssue(
                                severity='error',
                                code='RANDOM_STAR_IMPORT',
                                message='Импорт `from random import *` запрещён; используйте переданный rng.',
                                line=node.lineno,
                            )
                        )
                    elif alias.name != 'Random':
                        imported_random_funcs.add(alias.asname or alias.name)
                        issues.append(
                            ValidationIssue(
                                severity='error',
                                code='DIRECT_RANDOM_FORBIDDEN',
                                message=f'Запрещён прямой импорт `random.{alias.name}`; используйте rng ядра.',
                                line=node.lineno,
                            )
                        )

        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in FORBIDDEN_BUILTINS:
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='FORBIDDEN_BUILTIN',
                            message=f'Вызов встроенной функции `{node.func.id}` запрещён в плагинах.',
                            line=node.lineno,
                        )
                    )
                elif node.func.id in imported_random_funcs:
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='DIRECT_RANDOM_FORBIDDEN',
                            message=f'Запрещён прямой вызов `{node.func.id}()`; используйте rng ядра.',
                            line=node.lineno,
                        )
                    )
            elif isinstance(node.func, ast.Attribute):
                if (
                    isinstance(node.func.value, ast.Name)
                    and node.func.value.id in random_aliases
                    and node.func.attr in FORBIDDEN_RANDOM_CALLS
                ):
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='DIRECT_RANDOM_FORBIDDEN',
                            message=(
                                f'Запрещён вызов `{node.func.value.id}.{node.func.attr}()`: '
                                'случайные числа должны получаться только из генератора rng, переданного ядром.'
                            ),
                            line=node.lineno,
                        )
                    )
                if node.func.attr in {'__subclasses__', '__globals__', '__builtins__', '__import__'}:
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='INTROSPECTION_FORBIDDEN',
                            message=f'Обращение к служебному атрибуту `{node.func.attr}` запрещено.',
                            line=node.lineno,
                        )
                    )

        elif isinstance(node, ast.Attribute):
            if node.attr in {'__subclasses__', '__globals__', '__builtins__', '__code__', '__loader__'}:
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='INTROSPECTION_FORBIDDEN',
                        message=f'Доступ к служебному атрибуту `{node.attr}` запрещён.',
                        line=node.lineno,
                    )
                )

        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            for pattern in BROWSER_CODE_PATTERNS:
                if pattern.search(node.value):
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='BROWSER_CODE_FORBIDDEN',
                            message='Плагину запрещено содержать HTML-скрипты или код для браузера.',
                            line=node.lineno,
                        )
                    )
                    break

    # Проверяем отсутствие мутабельного глобального состояния между вызовами.
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for target in stmt.targets:
                if isinstance(target, ast.Name):
                    if target.id == 'PLUGIN':
                        continue
                    if _is_mutable_literal(stmt.value):
                        issues.append(
                            ValidationIssue(
                                severity='error',
                                code='MUTABLE_GLOBAL_STATE',
                                message=(
                                    f'Мутабельная глобальная переменная `{target.id}` запрещена: '
                                    'используйте кортежи/frozenset для констант и храните состояние только в задаче.'
                                ),
                                line=stmt.lineno,
                            )
                        )
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            if stmt.target.id != 'PLUGIN' and _is_mutable_literal(stmt.value):
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='MUTABLE_GLOBAL_STATE',
                        message=(
                            f'Мутабельная глобальная переменная `{stmt.target.id}` запрещена: '
                            'используйте неизменяемые структуры.'
                        ),
                        line=stmt.lineno,
                    )
                )

    return issues


def _validate_import_root(
    root: str, lineno: int, stdlib_names: frozenset[str], issues: list[ValidationIssue]
) -> None:
    if not root or root == '__future__':
        return
    if root in ALLOWED_CUSTOM_PACKAGES:
        return
    if root == 'app' or root.startswith('plugins'):
        issues.append(
            ValidationIssue(
                severity='error',
                code='INTERNAL_IMPORT_FORBIDDEN',
                message=f'Импорт `{root}` запрещён: плагин не может обращаться к ядру или другим плагинам.',
                line=lineno,
            )
        )
        return
    if root in FORBIDDEN_STDLIB_MODULES:
        issues.append(
            ValidationIssue(
                severity='error',
                code='FORBIDDEN_IMPORT',
                message=f'Импорт модуля `{root}` запрещён политикой безопасности плагинов.',
                line=lineno,
            )
        )
        return
    if root not in stdlib_names:
        issues.append(
            ValidationIssue(
                severity='error',
                code='THIRD_PARTY_IMPORT_FORBIDDEN',
                message=(
                    f'Сторонний пакет `{root}` запрещён: допустимы только стандартная библиотека Python '
                    'и пакет `sirius_gate_toolkit`.'
                ),
                line=lineno,
            )
        )


def validate_plugin_metadata(plugin: object, issues: list[ValidationIssue]) -> PluginMeta | None:
    if not isinstance(plugin, TaskPlugin):
        issues.append(
            ValidationIssue(
                severity='error',
                code='INVALID_PLUGIN_TYPE',
                message='Экспортируемый объект `PLUGIN` должен быть экземпляром `TaskPlugin`.',
            )
        )
        return None
    meta = getattr(plugin, 'meta', None)
    if not isinstance(meta, PluginMeta):
        issues.append(
            ValidationIssue(
                severity='error',
                code='MISSING_METADATA',
                message='Плагин обязан определять атрибут `meta: PluginMeta`.',
            )
        )
        return None

    if not NAME_PATTERN.match(meta.name):
        issues.append(
            ValidationIssue(
                severity='error',
                code='INVALID_NAME',
                message='Имя плагина должно состоять из 3–48 латинских строчных букв, цифр и `_`.',
            )
        )
    if not SEMVER_PATTERN.match(meta.version):
        issues.append(
            ValidationIssue(
                severity='error',
                code='INVALID_VERSION',
                message=f'Некорректный формат версии плагина `{meta.version}` (ожидается X.Y или X.Y.Z).',
            )
        )
    if not meta.author.strip():
        issues.append(
            ValidationIssue(
                severity='error', code='MISSING_AUTHOR', message='В метаданных плагина не указан автор.'
            )
        )
    if not meta.description.strip():
        issues.append(
            ValidationIssue(
                severity='error',
                code='MISSING_DESCRIPTION',
                message='В метаданных плагина не указано краткое описание.',
            )
        )
    if meta.toolkit_version != TOOLKIT_VERSION:
        issues.append(
            ValidationIssue(
                severity='error',
                code='TOOLKIT_VERSION_MISMATCH',
                message=(
                    f'Плагин написан для версии SiriusGate Toolkit `{meta.toolkit_version}`, '
                    f'но установлена версия платформы `{TOOLKIT_VERSION}`. Подключение отклонено.'
                ),
            )
        )
    return meta


def _collect_secret_strings(private_state: dict[str, Any]) -> set[str]:
    """Собрать явные секреты из private_state (ключи с префиксом secret_ или reference_answer)."""
    secrets_found: set[str] = set()
    for key, value in private_state.items():
        if key in {
            'reference_answer',
            'solution_signature',
            'hidden_rule',
            'secret_answer',
        } or key.startswith('secret_'):
            if isinstance(value, str) and len(value.strip()) >= 4:
                secrets_found.add(value.strip())
    return secrets_found


def _canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(',', ':'))


def validate_plugin_behavior(
    plugin: TaskPlugin,
    *,
    source_name: str = '<plugin>',
    timeout_seconds: float = DEFAULT_PLUGIN_TIMEOUT_SECONDS,
    seeds_per_level: int = 2,
) -> PluginValidationReport:
    """Динамическая проверка контракта, детерминированности, примитивов, изоляции и ответов."""
    started = time.perf_counter()
    issues: list[ValidationIssue] = []
    checks: dict[str, Any] = {}

    meta = validate_plugin_metadata(plugin, issues)
    checks['metadata_and_version'] = {
        'passed': not any(i.severity == 'error' for i in issues),
        'detail': (
            f'{meta.name} v{meta.version} (toolkit {meta.toolkit_version})'
            if meta is not None
            else 'Метаданные отсутствуют'
        ),
    }
    if meta is None or any(i.code == 'TOOLKIT_VERSION_MISMATCH' for i in issues):
        elapsed = int((time.perf_counter() - started) * 1000)
        return PluginValidationReport(
            source_name=source_name,
            passed=False,
            plugin_name=meta.name if meta else None,
            plugin_version=meta.version if meta else None,
            plugin_author=meta.author if meta else None,
            toolkit_version=meta.toolkit_version if meta else None,
            issues=issues,
            checks=checks,
            duration_ms=elapsed,
        )

    primitives_seen: set[str] = set()
    determinism_ok = True
    variant_validation_ok = True
    display_ok = True
    model_context_ok = True
    answer_check_ok = True
    generated_count = 0

    for difficulty in range(MIN_DIFFICULTY, MAX_DIFFICULTY + 1):
        for offset in range(seeds_per_level):
            seed = difficulty * 10_000 + offset * 137 + 42
            try:
                variant_a = run_with_timeout(
                    lambda d=difficulty, s=seed: plugin.generate_variant(d, make_rng(s), {}),
                    timeout_seconds=timeout_seconds,
                    label=f'{meta.name}.generate_variant',
                )
                variant_b = run_with_timeout(
                    lambda d=difficulty, s=seed: plugin.generate_variant(d, make_rng(s), {}),
                    timeout_seconds=timeout_seconds,
                    label=f'{meta.name}.generate_variant.repeat',
                )
            except Exception as error:  # noqa: BLE001
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='GENERATE_FAILED',
                        message=f'Ошибка генерации на уровне {difficulty} (seed={seed}): {error}',
                    )
                )
                determinism_ok = False
                continue

            if not isinstance(variant_a, GeneratedVariant) or not isinstance(variant_b, GeneratedVariant):
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='INVALID_VARIANT_RETURN',
                        message='generate_variant должен возвращать объект GeneratedVariant.',
                    )
                )
                determinism_ok = False
                continue

            generated_count += 1
            try:
                pub_a = _canonical_json(variant_a.public_state)
                priv_a = _canonical_json(variant_a.private_state)
                pub_b = _canonical_json(variant_b.public_state)
                priv_b = _canonical_json(variant_b.private_state)
            except (TypeError, ValueError) as error:
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='NON_JSON_STATE',
                        message=f'Состояние варианта не сериализуется в JSON: {error}',
                    )
                )
                determinism_ok = False
                continue

            if pub_a != pub_b or priv_a != priv_b or variant_a.prompt != variant_b.prompt:
                determinism_ok = False
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='NON_DETERMINISTIC_GENERATOR',
                        message=(
                            f'Генератор недетерминирован на уровне {difficulty}, seed={seed}: '
                            'повторный вызов с тем же RNG дал другой вариант.'
                        ),
                    )
                )

            try:
                validation = run_with_timeout(
                    lambda v=variant_a, d=difficulty: plugin.validate_variant(v, d),
                    timeout_seconds=timeout_seconds,
                    label=f'{meta.name}.validate_variant',
                )
                if not isinstance(validation, VariantValidation) or not validation.valid:
                    variant_validation_ok = False
                    reason = validation.reason if isinstance(validation, VariantValidation) else 'bad type'
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='VARIANT_VALIDATION_FAILED',
                            message=f'Сгенерированный вариант уровня {difficulty} (seed={seed}) не прошёл validate_variant: {reason}',
                        )
                    )
            except Exception as error:  # noqa: BLE001
                variant_validation_ok = False
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='VALIDATE_VARIANT_ERROR',
                        message=f'Исключение в validate_variant (уровень {difficulty}): {error}',
                    )
                )

            try:
                descriptor = run_with_timeout(
                    lambda pub=copy.deepcopy(variant_a.public_state): plugin.get_display(pub),
                    timeout_seconds=timeout_seconds,
                    label=f'{meta.name}.get_display',
                )
                if not isinstance(descriptor, SceneDescriptor):
                    display_ok = False
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='INVALID_DISPLAY_TYPE',
                            message='get_display должен возвращать SceneDescriptor.',
                        )
                    )
                else:
                    display_dict = descriptor.to_dict()
                    _canonical_json(display_dict)
                    for prim in display_dict['primitives']:
                        ptype = prim.get('type')
                        if ptype not in ALLOWED_PRIMITIVE_TYPES:
                            display_ok = False
                            issues.append(
                                ValidationIssue(
                                    severity='error',
                                    code='UNSUPPORTED_PRIMITIVE',
                                    message=f'Недопустимый графический примитив: {ptype!r}.',
                                )
                            )
                        else:
                            primitives_seen.add(ptype)
            except Exception as error:  # noqa: BLE001
                display_ok = False
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='DISPLAY_FAILED',
                        message=f'Ошибка get_display на уровне {difficulty}: {error}',
                    )
                )

            try:
                model_ctx = run_with_timeout(
                    lambda pub=copy.deepcopy(variant_a.public_state): plugin.get_model_context(pub),
                    timeout_seconds=timeout_seconds,
                    label=f'{meta.name}.get_model_context',
                )
                if not isinstance(model_ctx, dict):
                    model_context_ok = False
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='INVALID_MODEL_CONTEXT',
                            message='get_model_context должен возвращать dict.',
                        )
                    )
                else:
                    ctx_json = _canonical_json(model_ctx)
                    for secret in _collect_secret_strings(variant_a.private_state):
                        if secret in pub_a:
                            model_context_ok = False
                            issues.append(
                                ValidationIssue(
                                    severity='error',
                                    code='PRIVATE_LEAK_PUBLIC_STATE',
                                    message='Обнаружена утечка скрытого ответа в public_state.',
                                )
                            )
                        if secret in ctx_json:
                            model_context_ok = False
                            issues.append(
                                ValidationIssue(
                                    severity='error',
                                    code='PRIVATE_LEAK_MODEL_CONTEXT',
                                    message='Обнаружена утечка скрытого ответа в контексте языковой модели.',
                                )
                            )
            except Exception as error:  # noqa: BLE001
                model_context_ok = False
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='MODEL_CONTEXT_FAILED',
                        message=f'Ошибка get_model_context на уровне {difficulty}: {error}',
                    )
                )

            try:
                ref_answer, _ref_commands = run_with_timeout(
                    lambda priv=copy.deepcopy(variant_a.private_state): plugin.reference_answer(priv),
                    timeout_seconds=timeout_seconds,
                    label=f'{meta.name}.reference_answer',
                )
                if ref_answer:
                    checked_ok = run_with_timeout(
                        lambda ans=ref_answer, priv=copy.deepcopy(variant_a.private_state), pub=copy.deepcopy(variant_a.public_state): (
                            plugin.check_answer(ans, priv, pub)
                        ),
                        timeout_seconds=timeout_seconds,
                        label=f'{meta.name}.check_answer.reference',
                    )
                    if not isinstance(checked_ok, AnswerCheckResult) or not checked_ok.correct:
                        answer_check_ok = False
                        issues.append(
                            ValidationIssue(
                                severity='error',
                                code='REFERENCE_ANSWER_REJECTED',
                                message=(
                                    f'Эталонный ответ {ref_answer!r} отклонён функцией check_answer '
                                    f'на уровне {difficulty} (seed={seed}).'
                                ),
                            )
                        )
                checked_wrong = run_with_timeout(
                    lambda priv=copy.deepcopy(variant_a.private_state), pub=copy.deepcopy(variant_a.public_state): (
                        plugin.check_answer('__invalid_answer_probe__', priv, pub)
                    ),
                    timeout_seconds=timeout_seconds,
                    label=f'{meta.name}.check_answer.wrong',
                )
                if not isinstance(checked_wrong, AnswerCheckResult) or checked_wrong.correct:
                    answer_check_ok = False
                    issues.append(
                        ValidationIssue(
                            severity='error',
                            code='INVALID_ANSWER_ACCEPTED',
                            message='Некорректный контрольный ответ был ошибочно засчитан как верный.',
                        )
                    )
            except Exception as error:  # noqa: BLE001
                answer_check_ok = False
                issues.append(
                    ValidationIssue(
                        severity='error',
                        code='CHECK_ANSWER_FAILED',
                        message=f'Ошибка check_answer на уровне {difficulty}: {error}',
                    )
                )

    checks['determinism_levels_1_5'] = {
        'passed': determinism_ok and generated_count == 5 * seeds_per_level,
        'detail': f'Проверено вариантов: {generated_count} (уровни 1–5)',
    }
    checks['variant_validation'] = {
        'passed': variant_validation_ok,
        'detail': 'Все сгенерированные варианты прошли validate_variant'
        if variant_validation_ok
        else 'Есть варианты, не прошедшие validate_variant',
    }
    checks['declarative_display'] = {
        'passed': display_ok and bool(primitives_seen),
        'detail': f'Используемые примитивы: {", ".join(sorted(primitives_seen)) or "нет"}',
    }
    checks['model_context_isolation'] = {
        'passed': model_context_ok,
        'detail': 'Скрытые параметры и эталон не передаются участнику и БЯМ'
        if model_context_ok
        else 'Нарушена изоляция скрытых данных',
    }
    checks['answer_evaluation'] = {
        'passed': answer_check_ok,
        'detail': 'Эталонные ответы приняты, некорректные отклонены'
        if answer_check_ok
        else 'Ошибки в автоматической проверке ответа',
    }

    elapsed = int((time.perf_counter() - started) * 1000)
    passed = not any(item.severity == 'error' for item in issues)
    return PluginValidationReport(
        source_name=source_name,
        passed=passed,
        plugin_name=meta.name,
        plugin_version=meta.version,
        plugin_author=meta.author,
        toolkit_version=meta.toolkit_version,
        issues=issues,
        checks=checks,
        duration_ms=elapsed,
    )


def validate_plugin_file(
    path: str | Path, *, timeout_seconds: float = DEFAULT_PLUGIN_TIMEOUT_SECONDS, seeds_per_level: int = 2
) -> PluginValidationReport:
    """Полная проверка файла плагина (статическая + загрузка + динамическая)."""
    from .loader import load_plugin_file

    file_path = Path(path)
    loaded, report = load_plugin_file(
        file_path, timeout_seconds=timeout_seconds, seeds_per_level=seeds_per_level, raise_on_error=False
    )
    _ = loaded
    return report
