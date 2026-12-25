"""Regression tests for Mirror Lab physics and the organizer sandbox flow."""

import random
from dataclasses import replace
from itertools import product
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from plugins.mirror_lab import DIRECTIONS, PLUGIN, advance, operate, shortest, trace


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

    def test_sensor_requires_correct_route(self):
        for seed in range(20):
            variant = PLUGIN.generate_variant(3, random.Random(seed), {})
            public = variant.public_state
            board, slopes = public['board'], public['slopes']
            movable = [operation[1] for operation in public['commands'].values()]
            observations = set()
            for bits in product((0, 1), repeat=len(movable)):
                candidate = list(slopes)
                for index, bit in zip(movable, bits, strict=True):
                    candidate[index] = bit
                _, _, receiver, sensed = trace(board, candidate)
                if receiver == 'R1':
                    observations.add(sensed)
                    if not sensed:
                        wrong = dict(public, slopes=candidate)
                        self.assertFalse(PLUGIN.check_answer('done', variant.private_state, wrong).correct)
            self.assertEqual(observations, {False, True})

    def test_validator_rejects_impossible_and_already_solved(self):
        variant = PLUGIN.generate_variant(2, random.Random(42), {})
        public = variant.public_state
        board = public['board']
        wall = list(advance(board['source'], board['direction']))
        blocked = dict(board, walls=[*board['walls'], wall])
        impossible = replace(variant, public_state=dict(public, board=blocked))
        self.assertFalse(PLUGIN.validate_variant(impossible, 2).valid)

        slopes = public['slopes']
        for command in variant.private_state['route']:
            slopes = operate(slopes, public['commands'][command])
        solved = replace(variant, public_state=dict(public, slopes=list(slopes)))
        self.assertFalse(PLUGIN.validate_variant(solved, 2).valid)

    def test_validator_rejects_mirror_outside_solution(self):
        variant = PLUGIN.generate_variant(1, random.Random(42), {})
        public, private = variant.public_state, variant.private_state
        board = public['board']
        final_slopes = public['slopes']
        for command in private['route']:
            final_slopes = operate(final_slopes, public['commands'][command])
        path = set(trace(board, final_slopes)[0])
        unused = next(cell for cell in product(range(board['size']), repeat=2) if cell not in path)
        changed = dict(board, mirrors=[*board['mirrors'], list(unused)])
        slopes = [*public['slopes'], 0]
        extra = replace(variant, public_state=dict(public, board=changed, slopes=slopes),
                        private_state=dict(private, initial=slopes))
        self.assertFalse(PLUGIN.validate_variant(extra, 1).valid)


    def test_seed_variety(self):
        for difficulty in range(1, 6):
            layouts, decisions = set(), set()
            for seed in range(60):
                variant = PLUGIN.generate_variant(difficulty, random.Random(seed), {})
                self.assertTrue(PLUGIN.validate_variant(variant, difficulty).valid)
                board = variant.public_state['board']
                layouts.add((board['direction'], tuple(sorted(map(tuple, board['mirrors'])))))
                decisions.add(tuple(variant.private_state['route']) if difficulty < 5
                              else tuple(variant.public_state['series']))
            self.assertGreaterEqual(len(layouts), 40)
            self.assertGreaterEqual(len(decisions), 8 if difficulty == 1 else 10)


    def test_cheapest_solution_uses_more_moves_and_tracks_energy(self):
        for seed in range(30):
            variant = PLUGIN.generate_variant(4, random.Random(seed), {})
            public, private = variant.public_state, variant.private_state
            quick = shortest(public['board'], public['slopes'], public['commands'])
            self.assertIsNotNone(quick)
            self.assertLess(len(quick), len(private['route']))

            def play(route):
                state, hidden = public, private
                for label in route:
                    step = PLUGIN.apply_action('apply_op', {'op_id': f'drop:{label}:{label}'}, state, hidden)
                    self.assertTrue(step.accepted, step.message)
                    state, hidden = step.public_state, step.private_state
                return state, hidden

            expensive, hidden = play(quick)
            self.assertGreater(expensive['spent'], private['optimum'])
            self.assertFalse(PLUGIN.check_answer('done', hidden, expensive).correct)

            optimal, hidden = play(private['route'])
            self.assertTrue(PLUGIN.check_answer('done', hidden, optimal).correct)
            undo = PLUGIN.apply_action('undo', {}, optimal, hidden)
            last_price = public['prices'][private['route'][-1]]
            self.assertTrue(undo.accepted)
            self.assertEqual(undo.public_state['spent'], optimal['spent'] - last_price)
            reset = PLUGIN.apply_action('reset', {}, undo.public_state, undo.private_state)
            self.assertEqual(reset.public_state['spent'], 0)
            self.assertEqual(reset.public_state['slopes'], public['slopes'])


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
                        primitives = task['public_state']['scene']['primitives']
                        self.assertNotIn('circle', {primitive['type'] for primitive in primitives})
                        state = task['state']
                        self.assertFalse(send('answers', state=state, answer='done')['evaluation']['correct'])
                        operations = [cmd for cmd in task['reference_commands'] if cmd.startswith('/op ')]
                        if difficulty == 1:
                            labels = [cmd.split(':')[1] for cmd in operations]
                            undone_from = move(state, labels[0])
                            undone = send('interactions', state=undone_from, action_type='undo')
                            self.assertTrue(undone['accepted'])
                            self.assertEqual(undone['public_state']['moves'], 0)
                            longer = state
                            for label in [labels[0], labels[0], *labels]:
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
