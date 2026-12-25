"""Small Python programming tasks judged by a bounded AST interpreter.

Participant source is parsed, never compiled or executed by CPython. Only the
documented subset of Python below is interpreted, so imports, file access,
attributes and arbitrary calls cannot reach the server process.
"""

from __future__ import annotations

import ast
import random
from typing import Any

from app.task_support.family import FamilyCard, State, TaskFamily

FAMILY_KEY = 'python_programming'
VERSION = 'python-programming-v1'
KIND = 'python_programming'
MAX_STEPS = 10_000
MAX_INTEGER = 1_000_000_000


class InvalidProgram(ValueError):
    pass


class _Return(Exception):
    def __init__(self, value: int) -> None:
        self.value = value


def _integer(value: Any) -> int:
    if type(value) is not int or abs(value) > MAX_INTEGER:
        raise InvalidProgram('Используйте целые числа по модулю не больше 10⁹.')
    return value


class _Interpreter:
    def __init__(self, numbers: list[int]) -> None:
        self.variables: dict[str, Any] = {'numbers': tuple(numbers)}
        self.steps = 0

    def _step(self) -> None:
        self.steps += 1
        if self.steps > MAX_STEPS:
            raise InvalidProgram('Превышен лимит операций программы.')

    def expression(self, node: ast.expr) -> Any:
        self._step()
        if isinstance(node, ast.Constant) and type(node.value) is int:
            return _integer(node.value)
        if isinstance(node, ast.Name) and node.id in self.variables:
            return self.variables[node.id]
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = _integer(self.expression(node.operand))
            return _integer(value if isinstance(node.op, ast.UAdd) else -value)
        if isinstance(node, ast.BinOp) and isinstance(
            node.op, (ast.Add, ast.Sub, ast.Mult, ast.Mod, ast.FloorDiv)
        ):
            left, right = _integer(self.expression(node.left)), _integer(self.expression(node.right))
            if isinstance(node.op, ast.Add):
                return _integer(left + right)
            if isinstance(node.op, ast.Sub):
                return _integer(left - right)
            if isinstance(node.op, ast.Mult):
                return _integer(left * right)
            if right == 0:
                raise InvalidProgram('Деление на ноль.')
            return _integer(left % right if isinstance(node.op, ast.Mod) else left // right)
        if isinstance(node, ast.Compare) and len(node.ops) == 1:
            left, right = self.expression(node.left), self.expression(node.comparators[0])
            if type(left) is not int or type(right) is not int:
                raise InvalidProgram('Сравнивайте только целые числа.')
            op = node.ops[0]
            if isinstance(op, ast.Eq):
                return left == right
            if isinstance(op, ast.NotEq):
                return left != right
            if isinstance(op, ast.Lt):
                return left < right
            if isinstance(op, ast.LtE):
                return left <= right
            if isinstance(op, ast.Gt):
                return left > right
            if isinstance(op, ast.GtE):
                return left >= right
        raise InvalidProgram('Использована неподдерживаемая конструкция Python.')

    def block(self, statements: list[ast.stmt]) -> None:
        for statement in statements:
            self._step()
            if (
                isinstance(statement, ast.Assign)
                and len(statement.targets) == 1
                and isinstance(statement.targets[0], ast.Name)
            ):
                self.variables[statement.targets[0].id] = self.expression(statement.value)
            elif isinstance(statement, ast.AugAssign) and isinstance(statement.target, ast.Name):
                target = statement.target.id
                if target not in self.variables or not isinstance(statement.op, (ast.Add, ast.Sub)):
                    raise InvalidProgram('Поддерживаются только += и -= для объявленных переменных.')
                value = _integer(self.expression(statement.value))
                old = _integer(self.variables[target])
                self.variables[target] = _integer(
                    old + value if isinstance(statement.op, ast.Add) else old - value
                )
            elif isinstance(statement, ast.If):
                self.block(statement.body if self.expression(statement.test) else statement.orelse)
            elif (
                isinstance(statement, ast.For)
                and isinstance(statement.target, ast.Name)
                and not statement.orelse
            ):
                sequence = self.expression(statement.iter)
                if not isinstance(sequence, tuple):
                    raise InvalidProgram('Цикл for может перебирать только numbers.')
                for item in sequence:
                    self._step()
                    self.variables[statement.target.id] = item
                    self.block(statement.body)
            elif isinstance(statement, ast.Return) and statement.value is not None:
                raise _Return(_integer(self.expression(statement.value)))
            else:
                raise InvalidProgram('Использована неподдерживаемая конструкция Python.')


def _parse(source: str) -> list[ast.stmt]:
    try:
        module = ast.parse(source)
    except SyntaxError as error:
        raise InvalidProgram(f'Синтаксическая ошибка в строке {error.lineno}.') from error
    if len(module.body) != 1 or not isinstance(module.body[0], ast.FunctionDef):
        raise InvalidProgram('Нужна только одна функция def solve(numbers):')
    function = module.body[0]
    arguments = function.args
    if (
        function.name != 'solve'
        or len(arguments.args) != 1
        or arguments.args[0].arg != 'numbers'
        or arguments.posonlyargs
        or arguments.kwonlyargs
        or arguments.vararg
        or arguments.kwarg
        or arguments.defaults
        or function.decorator_list
        or function.returns
        or arguments.args[0].annotation
    ):
        raise InvalidProgram('Используйте сигнатуру def solve(numbers): без аннотаций и декораторов.')
    return function.body


def _run(statements: list[ast.stmt], numbers: list[int]) -> int:
    interpreter = _Interpreter(numbers)
    try:
        interpreter.block(statements)
    except _Return as result:
        return result.value
    raise InvalidProgram('Функция должна завершаться return с целым числом.')


def _expected(numbers: list[int], divisor: int, variant: str) -> int:
    matching = [number for number in numbers if number % divisor == 0]
    return sum(matching) if variant == 'sum' else len(matching)


def _sample(seed: int, difficulty: int) -> tuple[int, str, list[int]]:
    rng = random.Random(seed)
    divisor = rng.randint(2, 4 + difficulty)
    variant = rng.choice(('sum', 'count'))
    numbers = [rng.randint(-5 * difficulty, 8 * difficulty) for _ in range(5 + difficulty)]
    return divisor, variant, numbers


def generate(seed: int, difficulty: int, _context: State) -> tuple[State, State]:
    divisor, variant, sample = _sample(seed, difficulty)
    operation = 'сумму' if variant == 'sum' else 'количество'
    prompt = (
        f'Напишите на Python функцию solve(numbers), которая возвращает {operation} '
        f'элементов списка numbers, кратных {divisor}. Для пустого списка верните 0. '
        'Сервер проверит функцию на разных списках целых чисел.'
    )
    public = {
        'kind': KIND,
        'family': FAMILY_KEY,
        'language': 'Python',
        'prompt': prompt,
        'response_hint': 'Напишите функцию в редакторе и нажмите «Проверить программу».',
        'sample_input': sample,
        'sample_output': _expected(sample, divisor, variant),
        'supported_syntax': 'def, присваивание, +=, -=, for ... in numbers, if, return; целые числа и +, -, *, %, //, сравнения.',
    }
    private = {'divisor': divisor, 'variant': variant, 'difficulty': difficulty, 'seed': seed}
    return public, private


def evaluate(answer: str, private_state: State) -> State:
    try:
        statements = _parse(answer.strip())
        divisor = int(private_state['divisor'])
        variant = str(private_state['variant'])
        rng = random.Random(int(private_state['seed']) ^ 0xA117)
        cases = [[], [0], [divisor], [-divisor], [1, -1, divisor, -divisor]]
        for _ in range(18):
            cases.append([rng.randint(-50, 50) for _ in range(rng.randint(0, 15))])
    except InvalidProgram as error:
        return {'correct': False, 'should_finalize': False, 'feedback': str(error)}

    _, _, public_sample = _sample(int(private_state['seed']), int(private_state['difficulty']))
    try:
        if _run(statements, public_sample) != _expected(public_sample, divisor, variant):
            return {'correct': False, 'should_finalize': False, 'feedback': 'Ошибка на публичном примере.'}
    except InvalidProgram as error:
        return {'correct': False, 'should_finalize': False, 'feedback': str(error)}
    try:
        passed = all(_run(statements, numbers) == _expected(numbers, divisor, variant) for numbers in cases)
    except InvalidProgram:
        passed = False
    if not passed:
        return {
            'correct': False,
            'should_finalize': False,
            'feedback': 'Публичный пример пройден. Один из закрытых тестов не прошёл. Проверьте граничные случаи.',
        }
    return {'correct': True, 'should_finalize': True, 'feedback': 'Все тесты пройдены.'}


def _ai_context(public: State) -> State:
    return {
        'language': 'Python',
        'prompt': public['prompt'],
        'sample_input': public['sample_input'],
        'sample_output': public['sample_output'],
        'supported_syntax': public['supported_syntax'],
    }


FAMILY = TaskFamily(
    key=FAMILY_KEY,
    version=VERSION,
    card=FamilyCard(
        title='Программирование на Python',
        description='Напишите функцию на Python, проверьте её на тестах и получите наводящие подсказки ИИ.',
        weight=5,
    ),
    generate=generate,
    evaluate=evaluate,
    ai_context=_ai_context,
    reference_answer=lambda state: (
        'def solve(numbers):\n    result = 0\n    for number in numbers:\n        if number % '
        + str(state['divisor'])
        + ' == 0:\n            result += '
        + ('number' if state['variant'] == 'sum' else '1')
        + '\n    return result',
        [],
    ),
)
