from pathlib import Path
from random import Random

from app.ai.local_guide import classify
from sirius_gate_toolkit.loader import load_plugin_file

PLUGIN_PATH = Path(__file__).resolve().parents[1] / 'plugins' / 'beacon_geometry.py'


def test_every_level_adds_a_gate_and_can_be_completed():
    plugin = load_plugin_file(PLUGIN_PATH)[0].plugin
    for level in range(1, 6):
        for seed in range(25):
            variant = plugin.generate_variant(level, Random(seed), {})
            public, private = variant.public_state, variant.private_state
            assert len(private['chain']) == level + 1
            assert plugin.validate_variant(variant, level).valid
            assert not plugin.check_answer('done', private, public).correct
            answer, commands = plugin.reference_answer(private)
            assert plugin.check_answer(answer, private, public).correct
            assert not plugin.check_answer(answer.split('|')[-1], private, public).correct
            for command in commands[:-1]:
                result = plugin.apply_action('apply_op', {'op_id': command[4:]}, public, private)
                assert result.accepted
                public, private = result.public_state, result.private_state
            assert public['solved'] and plugin.check_answer('done', private, public).correct


def test_questions_are_classified():
    assert classify('С чего начать?') == 'method'
    assert classify('Дай ответ') == 'answer'
