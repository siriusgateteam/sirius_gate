"""Process boundary for loading and calling Toolkit plugins from the API."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryFile
from threading import BoundedSemaphore

from .contract import AnswerCheckResult, GeneratedVariant, PluginActionResult, PluginMeta, VariantValidation
from .loader import LoadedPlugin
from .sandbox_exec import PluginTimeoutError
from .validator import PluginValidationReport, ValidationIssue

MAX_SOURCE = 1_000_000
MAX_MESSAGE = 8 * 1024**2
WORKER_SLOTS = BoundedSemaphore(4)


@dataclass(frozen=True)
class SerializedScene:
    data: dict

    def to_dict(self):
        return self.data


@dataclass(frozen=True)
class ProcessPlugin:
    source: str
    name: str
    timeout: float
    isolated: bool

    def _command(self):
        toolkit = Path(__file__).resolve().parent
        if not self.isolated:
            return [sys._base_executable, '-I', '-S', '-B', str(toolkit / 'worker.py')]
        sandbox = shutil.which('bwrap') if sys.platform.startswith('linux') else None
        if sandbox is None:
            raise RuntimeError('External plugin execution requires Linux and Bubblewrap.')
        interpreter = Path(sys._base_executable).resolve()
        command = [
            sandbox,
            '--unshare-all',
            '--die-with-parent',
            '--new-session',
            '--cap-drop',
            'ALL',
            '--clearenv',
            '--dev',
            '/dev',
            '--proc',
            '/proc',
            '--tmpfs',
            '/tmp',
            '--chdir',
            '/tmp',
        ]
        for directory in ('/usr/lib', '/usr/local/lib', '/lib', '/lib64'):
            if Path(directory).is_dir():
                command.extend(('--ro-bind', directory, directory))
        command.extend(
            (
                '--ro-bind',
                str(interpreter),
                str(interpreter),
                '--ro-bind',
                str(toolkit),
                '/sdk/sirius_gate_toolkit',
                '--',
                str(interpreter),
                '-I',
                '-S',
                '-B',
                '/sdk/sirius_gate_toolkit/worker.py',
            )
        )
        return command

    def call(self, method, *args):
        data = json.dumps(
            {
                'source': self.source,
                'name': self.name,
                'timeout': self.timeout,
                'method': method,
                'args': args,
            },
            ensure_ascii=True,
            allow_nan=False,
        ).encode('ascii')
        if len(data) > MAX_MESSAGE:
            raise ValueError('Plugin input exceeds the size limit.')
        timeout = self.timeout * 12 if method == 'validate' else self.timeout
        environment = {key: os.environ[key] for key in ('SYSTEMROOT', 'WINDIR') if key in os.environ}
        if not WORKER_SLOTS.acquire(timeout=self.timeout):
            raise PluginTimeoutError('Plugin worker capacity exhausted.')
        try:
            with TemporaryFile() as output:
                try:
                    result = subprocess.run(
                        self._command(),
                        input=data,
                        stdout=output,
                        stderr=subprocess.DEVNULL,
                        env=environment,
                        cwd=Path(sys.base_prefix),
                        timeout=timeout,
                        check=False,
                    )
                except subprocess.TimeoutExpired as error:
                    raise PluginTimeoutError(f'Plugin worker exceeded its time limit ({method}).') from error
                if result.returncode or output.tell() > MAX_MESSAGE:
                    raise RuntimeError(f'Plugin worker failed ({method}).')
                output.seek(0)
                return json.load(output)
        finally:
            WORKER_SLOTS.release()

    def generate_variant(self, difficulty, rng, context):
        return GeneratedVariant(**self.call('generate_variant', difficulty, rng.getstate(), context))

    def validate_variant(self, variant, difficulty):
        return VariantValidation(**self.call('validate_variant', asdict(variant), difficulty))

    def get_display(self, public):
        return SerializedScene(self.call('get_display', public))

    def check_answer(self, answer, private, public):
        return AnswerCheckResult(**self.call('check_answer', answer, private, public))

    def apply_action(self, action, payload, public, private):
        result = self.call('apply_action', action, payload, public, private)
        if result['evaluation'] is not None:
            result['evaluation'] = AnswerCheckResult(**result['evaluation'])
        return PluginActionResult(**result)

    def get_model_context(self, public):
        return self.call('get_model_context', public)

    def reference_answer(self, private):
        answer, commands = self.call('reference_answer', private)
        return answer, commands

    def debug_details(self, private):
        return self.call('debug_details', private)


def load_process_plugin(source, name, timeout, isolated, path=None, *, seeds=2):
    if len(source.encode('utf-8')) > MAX_SOURCE:
        return rejected(name, 'Plugin source exceeds the size limit.')
    plugin = ProcessPlugin(source, name, timeout, isolated)
    try:
        result = plugin.call('validate', seeds)
    except (RuntimeError, ValueError, OSError, PluginTimeoutError) as error:
        return rejected(name, str(error))
    report_fields = result['report']
    report_fields['issues'] = [ValidationIssue(**issue) for issue in report_fields['issues']]
    report = PluginValidationReport(**report_fields)
    if not report.passed:
        return None, report
    fields = result['meta']
    for key in ('aliases', 'readable_versions', 'variants'):
        fields[key] = tuple(tuple(item) if isinstance(item, list) else item for item in fields[key])
    return LoadedPlugin(plugin, PluginMeta(**fields), path, report), report


def rejected(name, message):
    return None, PluginValidationReport(
        name, False, issues=[ValidationIssue('error', 'PLUGIN_WORKER_FAILED', message)]
    )
