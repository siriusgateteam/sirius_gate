from __future__ import annotations

import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.tasks import FAMILIES
from sirius_gate_toolkit import (
    ALLOWED_PRIMITIVE_TYPES,
    TOOLKIT_VERSION,
    PluginTimeoutError,
    check_plugin_source_static,
    load_plugin_file,
    load_plugin_source,
    make_rng,
    run_with_timeout,
)

PLUGINS_DIR = Path(__file__).resolve().parent.parent / 'plugins'
BEACON_PLUGIN_PATH = PLUGINS_DIR / 'beacon_geometry.py'


def auth(token: str) -> dict[str, str]:
    return {'Authorization': f'Bearer {token}'}


def _client(tmp_path: Path, *, plugins_dir: Path | None = None) -> TestClient:
    settings = Settings(
        database_url=f'sqlite:///{tmp_path / "toolkit.db"}',
        organizer_code='ORBIT-ADMIN',
        security_secret='test-token-secret-that-is-long',
        code_hmac_secret='test-code-secret-that-is-different',
        plugins_dir=str(plugins_dir) if plugins_dir is not None else None,
        plugin_timeout_seconds=2.0,
    )
    return TestClient(create_app(settings))


@pytest.mark.parametrize(
    ('bad_code', 'expected_code'),
    [
        ('import os\n', 'FORBIDDEN_IMPORT'),
        ('import socket\n', 'FORBIDDEN_IMPORT'),
        ('import sqlite3\n', 'FORBIDDEN_IMPORT'),
        ('import pathlib\n', 'FORBIDDEN_IMPORT'),
        ('import requests\n', 'THIRD_PARTY_IMPORT_FORBIDDEN'),
        ('from app.main import app\n', 'INTERNAL_IMPORT_FORBIDDEN'),
        ('import random\ndef f(): return random.randint(1, 5)\n', 'DIRECT_RANDOM_FORBIDDEN'),
        ('from random import choice\n', 'DIRECT_RANDOM_FORBIDDEN'),
        ('def f(): return open("/etc/passwd")\n', 'FORBIDDEN_BUILTIN'),
        ('def f(): return eval("1+1")\n', 'FORBIDDEN_BUILTIN'),
        ('HTML = "<script>alert(1)</script>"\n', 'BROWSER_CODE_FORBIDDEN'),
        ('CACHE = {}\n', 'MUTABLE_GLOBAL_STATE'),
    ],
)
def test_static_security_blocks_forbidden_constructs(bad_code: str, expected_code: str):
    issues = check_plugin_source_static(bad_code, source_name='bad.py')
    codes = {issue.code for issue in issues if issue.severity == 'error'}
    assert expected_code in codes


def test_incompatible_toolkit_version_is_rejected():
    source = """
from sirius_gate_toolkit import (
    AnswerCheckResult, GeneratedVariant, PluginMeta, PointPrimitive,
    SceneBounds, SceneDescriptor, TaskPlugin, VariantValidation,
)

class FuturePlugin(TaskPlugin):
    meta = PluginMeta(
        name='future_plugin',
        title='Плагин будущей версии',
        version='1.0.0',
        author='Автор',
        description='Тест несовместимости версии платформы.',
        toolkit_version='9.9',
    )
    def generate_variant(self, difficulty, rng, context):
        return GeneratedVariant('Тест', {'x': 1}, {'ans': '1'})
    def validate_variant(self, variant, difficulty):
        return VariantValidation(True)
    def check_answer(self, answer, private_state, public_state):
        return AnswerCheckResult(answer == '1', 1.0 if answer == '1' else 0.0, 'ok')
    def get_display(self, public_state):
        return SceneDescriptor(
            title='Тест',
            bounds=SceneBounds(0, 5, 0, 5),
            primitives=(PointPrimitive(id='p1', x=1, y=1),),
        )
    def get_model_context(self, public_state):
        return {'x': public_state['x']}

PLUGIN = FuturePlugin()
"""
    loaded, report = load_plugin_source(source, source_name='future.py', raise_on_error=False)
    assert loaded is None
    assert report.passed is False
    assert any(issue.code == 'TOOLKIT_VERSION_MISMATCH' for issue in report.errors)
    assert '9.9' in report.errors[0].message and TOOLKIT_VERSION in report.errors[0].message


def test_private_leak_in_model_context_is_detected():
    source = """
from sirius_gate_toolkit import (
    AnswerCheckResult, GeneratedVariant, PluginMeta, PointPrimitive,
    SceneBounds, SceneDescriptor, TOOLKIT_VERSION, TaskPlugin, VariantValidation,
)

class LeakyPlugin(TaskPlugin):
    meta = PluginMeta(
        name='leaky_plugin',
        title='Утечка секрета',
        version='1.0.0',
        author='Автор',
        description='Проверяет защиту от утечки скрытого ответа.',
        toolkit_version=TOOLKIT_VERSION,
    )
    def generate_variant(self, difficulty, rng, context):
        code = f'SECRET-{difficulty}-{rng.randint(100, 999)}'
        return GeneratedVariant('Тест', {'difficulty': difficulty}, {'reference_answer': code})
    def validate_variant(self, variant, difficulty):
        return VariantValidation(True)
    def check_answer(self, answer, private_state, public_state):
        ok = answer == private_state['reference_answer']
        return AnswerCheckResult(ok, 1.0 if ok else 0.0, 'ok')
    def get_display(self, public_state):
        return SceneDescriptor(
            title='Тест',
            bounds=SceneBounds(0, 5, 0, 5),
            primitives=(PointPrimitive(id='p1', x=1, y=1),),
        )
    def get_model_context(self, public_state):
        return {'difficulty': public_state['difficulty']}
    def reference_answer(self, private_state):
        return private_state['reference_answer'], []

PLUGIN = LeakyPlugin()
"""
    # Убеждаемся, что корректный вариант без утечки проходит...
    loaded_ok, report_ok = load_plugin_source(source, source_name='clean.py', raise_on_error=False)
    assert loaded_ok is not None and report_ok.passed is True

    # ...а версия с утечкой секрета в public_state блокируется.
    leaky_source = source.replace("{'difficulty': difficulty}", "{'difficulty': difficulty, 'leaked': code}")
    loaded_bad, report_bad = load_plugin_source(leaky_source, source_name='leaky.py', raise_on_error=False)
    assert loaded_bad is None and report_bad.passed is False
    assert any(issue.code == 'PRIVATE_LEAK_PUBLIC_STATE' for issue in report_bad.errors)


def test_plugin_timeout_guard_triggers():
    with pytest.raises(PluginTimeoutError):
        run_with_timeout(lambda: time.sleep(0.5), timeout_seconds=0.05, label='slow_test')


def test_beacon_geometry_plugin_passes_full_verification_and_uses_all_8_primitives():
    loaded, report = load_plugin_file(BEACON_PLUGIN_PATH, seeds_per_level=3, raise_on_error=True)
    assert loaded is not None
    assert report.passed is True
    assert report.plugin_name == 'beacon_geometry'
    assert report.toolkit_version == TOOLKIT_VERSION
    assert not report.errors

    plugin = loaded.plugin
    seen_primitives: set[str] = set()
    for difficulty in range(1, 6):
        variant = plugin.generate_variant(difficulty, make_rng(1000 + difficulty), {})
        val = plugin.validate_variant(variant, difficulty)
        assert val.valid is True

        # Проверяем дескриптор сцены до и после расстановки эталона.
        scene_initial = plugin.get_display(variant.public_state).to_dict()
        seen_primitives.update(p['type'] for p in scene_initial['primitives'])

        pub = variant.public_state
        priv = variant.private_state
        for command in plugin.reference_answer(priv)[1][:-1]:
            res = plugin.apply_action('apply_op', {'op_id': command.removeprefix('/op ')}, pub, priv)
            assert res.accepted is True
            pub, priv = res.public_state, res.private_state
        scene_after = plugin.get_display(pub).to_dict()
        seen_primitives.update(p['type'] for p in scene_after['primitives'])

        # Проверка ответа /answer done после интерактивной сборки.
        checked = plugin.check_answer('done', priv, pub)
        assert checked.correct is True
        assert checked.continuous_score == 1.0

        # Контекст для БЯМ не содержит скрытых параметров.
        ai_ctx = plugin.get_model_context(pub)
        assert 'optimal_cost' not in ai_ctx
        assert 'optimal_placements' not in ai_ctx
        assert 'reference_answer' not in ai_ctx

    assert seen_primitives == ALLOWED_PRIMITIVE_TYPES


def test_beacon_geometry_drag_drop_undo_reset_and_interference_block():
    loaded, _report = load_plugin_file(BEACON_PLUGIN_PATH, seeds_per_level=1, raise_on_error=True)
    assert loaded is not None
    plugin = loaded.plugin
    variant = plugin.generate_variant(3, make_rng(777), {})
    pub, priv = variant.public_state, variant.private_state

    blocked_site = next(site for site in pub['sites'] if site['blocked'])
    active_sites = [site for site in pub['sites'] if not site['blocked']]
    beacon_id = pub['beacons'][0]['id']

    # Установка в узел в эллипсе помех отклоняется.
    blocked_res = plugin.apply_action(
        'apply_op', {'op_id': f'drop:{beacon_id}:{blocked_site["id"]}'}, pub, priv
    )
    assert blocked_res.accepted is False
    assert blocked_res.reason == 'blocked_by_interference'

    # Drag-and-drop установка -> перенос на другой узел -> undo -> reset.
    s1, s2 = active_sites[0]['id'], active_sites[1]['id']
    r1 = plugin.apply_action('apply_op', {'op_id': f'drop:{beacon_id}:{s1}'}, pub, priv)
    assert r1.accepted is True and r1.public_state['placements'] == {s1: beacon_id}

    r2 = plugin.apply_action('apply_op', {'op_id': f'move:{s1}:{s2}'}, r1.public_state, r1.private_state)
    assert r2.accepted is True and r2.public_state['placements'] == {s2: beacon_id}

    r3 = plugin.apply_action('undo', {}, r2.public_state, r2.private_state)
    assert r3.accepted is True and r3.public_state['placements'] == {s1: beacon_id}

    r4 = plugin.apply_action('reset', {}, r3.public_state, r3.private_state)
    assert r4.accepted is True and r4.public_state['placements'] == {}


def test_end_to_end_plugin_in_contest_sandbox_and_telemetry(tmp_path: Path):
    # Копируем рабочий плагин и добавляем заведомо несовместимый плагин во временную папку.
    plugin_dir = tmp_path / 'plugins'
    plugin_dir.mkdir()
    (plugin_dir / 'beacon_geometry.py').write_text(
        BEACON_PLUGIN_PATH.read_text(encoding='utf-8'), encoding='utf-8'
    )
    (plugin_dir / 'bad_version.py').write_text(
        'from sirius_gate_toolkit import PluginMeta, TaskPlugin\n'
        'class Bad(TaskPlugin):\n'
        '    meta = PluginMeta("bad_ver", "Bad", "1.0", "A", "D", toolkit_version="0.1")\n'
        '    def generate_variant(self, d, r, c): pass\n'
        '    def validate_variant(self, v, d): pass\n'
        '    def check_answer(self, a, p, u): pass\n'
        '    def get_display(self, u): pass\n'
        '    def get_model_context(self, u): pass\n'
        'PLUGIN = Bad()\n',
        encoding='utf-8',
    )

    with _client(tmp_path, plugins_dir=plugin_dir) as client:
        organizer = client.post('/api/v1/access/redeem', json={'code': 'ORBIT-ADMIN'}).json()['access_token']

        # 1. Проверяем статус плагинов: валидный подключён, несовместимый отклонён с пояснением.
        plugins_status = client.get('/api/v1/plugins', headers=auth(organizer)).json()
        assert plugins_status['toolkit_version'] == TOOLKIT_VERSION
        assert [item['name'] for item in plugins_status['loaded']] == ['beacon_geometry']
        assert [item['source_file'] for item in plugins_status['rejected']] == ['bad_version.py']
        assert plugins_status['rejected'][0]['report']['issues'][0]['code'] in {
            'TOOLKIT_VERSION_MISMATCH',
            'PLUGIN_WORKER_FAILED',
        }

        # 2. Проверяем работу плагина в песочнице организатора.
        sb = client.post(
            '/api/v1/sandbox/tasks',
            headers=auth(organizer),
            json={'family': 'beacon_geometry', 'difficulty': 2, 'seed': 12345},
        )
        assert sb.status_code == 200
        sb_body = sb.json()
        assert sb_body['public_state']['kind'] == 'toolkit_canvas'
        assert sb_body['reference_answer']
        sb_ans = client.post(
            '/api/v1/sandbox/answers',
            headers=auth(organizer),
            json={
                'family': 'beacon_geometry',
                'answer': sb_body['reference_answer'],
                'state': sb_body['state'],
            },
        )
        assert sb_ans.status_code == 200
        assert sb_ans.json()['evaluation']['correct'] is True

        # 3. Проводим полноценный контест участника с drag-and-drop ходами и выгрузкой журнала.
        contest = client.post(
            '/api/v1/contests',
            headers=auth(organizer),
            json={
                'title': 'Испытание с плагином маяков',
                'duration_minutes': 30,
                'task_config': {
                    'families': [
                        {
                            'family': 'beacon_geometry',
                            'enabled': True,
                            'weight': 10,
                            'initial_difficulty': 1,
                            'max_difficulty': 5,
                        }
                    ]
                },
            },
        ).json()
        contest_id = contest['id']
        enrolled = client.post(
            f'/api/v1/contests/{contest_id}/enrollments',
            headers=auth(organizer),
            json={'participants': [{'external_ref': 'p1', 'display_name': 'Тестовый Участник'}]},
        ).json()
        enrollment_id = enrolled['items'][0]['id']
        code = client.post(
            f'/api/v1/contests/{contest_id}/codes', headers=auth(organizer), json={'rotate': False}
        ).json()['items'][0]['code']
        client.post(f'/api/v1/contests/{contest_id}/publish', headers=auth(organizer))

        participant = client.post('/api/v1/access/redeem', json={'code': code}).json()['access_token']
        client.post('/api/v1/participant/attempts/start', headers=auth(participant))
        task = client.post('/api/v1/participant/tasks/next', headers=auth(participant)).json()['task']
        assert task['family'] == 'beacon_geometry'
        assert task['public_state']['kind'] == 'toolkit_canvas'

        forbidden = client.get(
            f'/api/v1/participant/tasks/{task["id"]}/debug-answer', headers=auth(participant)
        )
        assert forbidden.status_code == 403
        with client.app.state.database.session_factory() as session:
            from app.models import TaskInstance
            from app.task_flow import private_state_of

            stored = session.get(TaskInstance, task['id'])
            _, commands = FAMILIES['beacon_geometry'].reference_answer(private_state_of(stored))
        drop_commands = [cmd for cmd in commands if cmd.startswith('/op ')]
        assert len(drop_commands) >= 2

        for idx, cmd in enumerate(drop_commands):
            op_id = cmd.removeprefix('/op ').strip()
            move = client.post(
                f'/api/v1/participant/tasks/{task["id"]}/interactions',
                headers=auth(participant),
                json={'client_action_id': f'drag-step-{idx}', 'action_type': 'apply_op', 'op_id': op_id},
            )
            assert move.status_code == 200
            assert move.json()['accepted'] is True

        submit = client.post(
            f'/api/v1/participant/tasks/{task["id"]}/answer',
            headers=auth(participant),
            json={'answer': 'done'},
        )
        assert submit.status_code == 200
        assert submit.json()['task']['status'] == 'answered'

        # Выгрузка журнала содержит записанные drag-and-drop ходы.
        log_resp = client.get(
            f'/api/v1/contests/{contest_id}/enrollments/{enrollment_id}/telemetry', headers=auth(organizer)
        )
        assert log_resp.status_code == 200
        assert 'task_interaction_submitted' in log_resp.text
        assert 'drop:' not in log_resp.text

        # 4. Проверяем API валидации исходного кода плагина.
        val_resp = client.post(
            '/api/v1/plugins/validate',
            headers=auth(organizer),
            json={'filename': 'bad.py', 'source': 'import os\n'},
        )
        assert val_resp.status_code == 200
        assert val_resp.json()['report']['passed'] is False
        assert val_resp.json()['report']['issues'][0]['code'] in {'FORBIDDEN_IMPORT', 'PLUGIN_WORKER_FAILED'}
        (plugin_dir / 'beacon_geometry.py').unlink()
        synced = client.post('/api/v1/plugins/sync', headers=auth(organizer)).json()
        assert [item['name'] for item in synced['loaded']] == ['beacon_geometry']
        assert 'beacon_geometry' in FAMILIES
        assert client.get('/api/v1/ready').status_code == 503

    # После закрытия приложения плагин корректно выгружен и не загрязняет реестр встроенных задач.
    assert 'beacon_geometry' not in FAMILIES
