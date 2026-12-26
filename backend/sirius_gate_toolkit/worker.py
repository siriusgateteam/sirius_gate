"""JSON endpoint executed in a short-lived plugin worker process."""

from __future__ import annotations

import json
import random
import sys
from dataclasses import asdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sirius_gate_toolkit.contract import GeneratedVariant, TaskPlugin  # noqa: E402
from sirius_gate_toolkit.loader import _restricted_builtins, load_plugin_source  # noqa: E402


def dispatch(request):
    source, name = request['source'], request['name']
    method = request['method']
    if method == 'validate':
        loaded, report = load_plugin_source(
            source,
            source_name=name,
            timeout_seconds=request['timeout'],
            seeds_per_level=request['args'][0],
            raise_on_error=False,
        )
        return {'meta': asdict(loaded.meta) if loaded else None, 'report': asdict(report)}

    namespace = {
        '__name__': 'sirius_gate_plugin_worker',
        '__file__': name,
        '__builtins__': _restricted_builtins(),
    }
    exec(compile(source, name, 'exec'), namespace)  # noqa: S102
    plugin = namespace['PLUGIN']
    if not isinstance(plugin, TaskPlugin):
        raise TypeError('Invalid plugin export')
    args = request['args']
    if method == 'generate_variant':
        rng = random.Random()
        state = args[1]
        rng.setstate((state[0], tuple(state[1]), state[2]))
        return asdict(plugin.generate_variant(args[0], rng, args[2]))
    if method == 'validate_variant':
        return asdict(plugin.validate_variant(GeneratedVariant(**args[0]), args[1]))
    if method == 'get_display':
        return plugin.get_display(args[0]).to_dict()
    if method in {'check_answer', 'apply_action'}:
        return asdict(getattr(plugin, method)(*args))
    if method in {'get_model_context', 'reference_answer', 'debug_details'}:
        return getattr(plugin, method)(*args)
    raise ValueError('Unknown plugin operation')


def main():
    if sys.platform.startswith('linux'):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (256 * 1024**2, 256 * 1024**2))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8 * 1024**2, 8 * 1024**2))
        resource.setrlimit(resource.RLIMIT_NOFILE, (32, 32))
    result = dispatch(json.load(sys.stdin))
    json.dump(result, sys.stdout, ensure_ascii=True, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()
