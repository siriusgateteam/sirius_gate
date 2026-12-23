"""Regression tests for Mirror Lab physics and the organizer sandbox flow."""

import random
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from plugins.mirror_lab import DIRECTIONS, PLUGIN, trace


class MirrorLabTest(unittest.TestCase):
    def test_reflections_and_exit(self):
        expected = ((3, 2, 1, 0), (1, 0, 3, 2))
        for slope, turns in enumerate(expected):
            for incoming, (dx, dy) in enumerate(DIRECTIONS):
                with self.subTest(slope=slope, incoming=incoming):
                    board = dict(size=5, source=[2 - dx, 2 - dy], direction=incoming,
                                 mirrors=[[2, 2]], walls=[], receivers={}, sensor=[])
                    path, outcome, receiver, sensed = trace(board, [slope])
                    ox, oy = DIRECTIONS[turns[incoming]]
                    self.assertEqual(path[2], (2 + ox, 2 + oy))
                    self.assertEqual((outcome, receiver, sensed), ('edge', None, False))
                    self.assertTrue(any(c in (-0.5, 4.5) for c in path[-1]))

    def test_cycle(self):
        board = dict(size=5, source=[2, 3], direction=0, mirrors=[[3, 3], [3, 1], [1, 1], [1, 3]],
                     walls=[], receivers={}, sensor=[])
        path, outcome, _, _ = trace(board, [1, 0, 1, 0])
        self.assertEqual(outcome, 'cycle')
        self.assertEqual(path[-1], (3, 3))

    def test_level_two_wall_and_level_three_sensor(self):
        for difficulty in (2, 3):
            variant = PLUGIN.generate_variant(difficulty, random.Random(42), {})
            board, slopes = variant.public_state['board'], variant.public_state['slopes']
            _, outcome, receiver, sensed = trace(board, slopes)
            self.assertEqual(outcome, 'wall' if difficulty == 2 else 'receiver')
            if difficulty == 3:
                self.assertEqual(receiver, 'R1')
                self.assertFalse(sensed)
                self.assertFalse(PLUGIN.check_answer('done', variant.private_state, variant.public_state).correct)
                self.assertEqual(trace(board, [1, 0, 1, 1, 0])[1:], ('receiver', 'R1', True))

    def test_sandbox_all_levels(self):
        with tempfile.TemporaryDirectory() as tmp:
            settings = Settings(
                database_url=f'sqlite:///{Path(tmp).as_posix()}/mirror.db',
                organizer_code='ORBIT-ADMIN',
                security_secret='test-token-secret-that-is-long',
                code_hmac_secret='test-code-secret-that-is-different',
                plugins_dir=str(Path(__file__).resolve().parents[1] / 'plugins'),
            )
            with TestClient(create_app(settings)) as client:
                token = client.post('/api/v1/access/redeem', json={'code': 'ORBIT-ADMIN'}).json()['access_token']
                headers = {'Authorization': f'Bearer {token}'}

                def send(endpoint, **data):
                    response = client.post(f'/api/v1/sandbox/{endpoint}', headers=headers,
                                           json={'family': 'mirror_lab', **data})
                    self.assertEqual(response.status_code, 200, response.text)
                    return response.json()

                def move(state, label):
                    result = send('interactions', state=state, action_type='apply_op',
                                  op_id=f'drop:{label}:{label}')
                    self.assertTrue(result['accepted'], result)
                    return result['state']

                for difficulty in range(1, 6):
                    with self.subTest(difficulty=difficulty):
                        task = send('tasks', difficulty=difficulty, seed=42)
                        self.assertEqual(task['public_state']['kind'], 'toolkit_canvas')
                        state = task['state']
                        self.assertFalse(send('answers', state=state, answer='done')['evaluation']['correct'])
                        operations = [cmd for cmd in task['reference_commands'] if cmd.startswith('/op ')]
                        if difficulty == 1:
                            self.assertEqual(len(operations), 2)
                            self.assertEqual({cmd.split(':')[1] for cmd in operations}, {'M1', 'M2'})
                            longer = state
                            for label in ('M1', 'M1', 'M1', 'M2'):
                                longer = move(longer, label)
                            check = send('answers', state=longer, answer='done')
                            self.assertFalse(check['evaluation']['correct'])
                            self.assertFalse(check['evaluation']['efficient'])
                            reset = send('interactions', state=longer, action_type='reset')
                            self.assertTrue(reset['accepted'])
                            self.assertFalse(send('answers', state=reset['state'],
                                                  answer='done')['evaluation']['correct'])
                        if difficulty == 5:
                            rejected = client.post('/api/v1/sandbox/interactions', headers=headers,
                                                   json={'family': 'mirror_lab', 'state': state,
                                                         'action_type': 'apply_op', 'op_id': 'drop:A:A'})
                            self.assertFalse(rejected.json()['accepted'])
                            expected = operations[0].split(':')[1]
                            other = next(label for label in ('R1', 'R2') if label != expected)
                            wrong = send('answers', state=move(state, other), answer='done')
                            self.assertFalse(wrong['evaluation']['correct'])
                        for command in operations:
                            state = move(state, command.split(':')[1])
                        verdict = send('answers', state=state, answer='done')
                        self.assertTrue(verdict['evaluation']['correct'], verdict)
                        self.assertTrue(verdict['finalized'], verdict)
