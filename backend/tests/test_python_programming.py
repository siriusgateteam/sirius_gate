from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.tasks.python_programming import evaluate, generate


def _solution(private: dict) -> str:
    update = 'number' if private['variant'] == 'sum' else '1'
    return (
        'def solve(numbers):\n'
        '    result = 0\n'
        '    for number in numbers:\n'
        f'        if number % {private["divisor"]} == 0:\n'
        f'            result += {update}\n'
        '    return result'
    )


def test_generated_programs_are_deterministic_and_judged() -> None:
    for seed in range(20):
        public, private = generate(seed, 3, {})
        assert (public, private) == generate(seed, 3, {})
        assert evaluate(_solution(private), private)['correct'] is True
        assert evaluate('def solve(numbers):\n    return 0', private)['should_finalize'] is False


def test_unsafe_and_unbounded_programs_are_rejected() -> None:
    _, private = generate(31, 2, {})
    for source in (
        'import os\ndef solve(numbers):\n    return 0',
        'def solve(numbers):\n    return open("secret")',
        'def solve(numbers):\n    return numbers.__class__',
        'def solve(numbers):\n    value = 999999999999999999999\n    return value',
    ):
        result = evaluate(source, private)
        assert result['correct'] is False
        assert result['should_finalize'] is False


def test_sandbox_checks_program_and_allows_retry(tmp_path) -> None:
    settings = Settings(
        database_url=f'sqlite:///{tmp_path / "python.db"}',
        organizer_code='ORBIT-ADMIN',
        security_secret='test-token-secret-that-is-long',
        code_hmac_secret='test-code-secret-that-is-different',
    )
    with TestClient(create_app(settings)) as client:
        token = client.post('/api/v1/access/redeem', json={'code': 'ORBIT-ADMIN'}).json()['access_token']
        headers = {'Authorization': f'Bearer {token}'}
        response = client.post(
            '/api/v1/sandbox/tasks',
            headers=headers,
            json={'family': 'python_programming', 'seed': 42, 'difficulty': 2},
        )
        assert response.status_code == 200
        task = response.json()
        assert task['public_state']['kind'] == 'python_programming'
        wrong = client.post(
            '/api/v1/sandbox/answers',
            headers=headers,
            json={'family': 'python_programming', 'answer': 'def solve(numbers):\n    return 0', 'state': task['state']},
        )
        assert wrong.status_code == 200
        assert wrong.json()['finalized'] is False
        correct = client.post(
            '/api/v1/sandbox/answers',
            headers=headers,
            json={'family': 'python_programming', 'answer': task['reference_answer'], 'state': task['state']},
        )
        assert correct.status_code == 200
        assert correct.json()['finalized'] is True
        assert correct.json()['evaluation']['correct'] is True
