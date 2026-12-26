from __future__ import annotations

import json
import re
from datetime import datetime

from .models import (
    AiTurn,
    AiTurnStatus,
    Attempt,
    AttemptEvent,
    Contest,
    Enrollment,
    TaskInstance,
    as_utc,
    utc_now,
)
from .tasks import FAMILIES

TELEMETRY_FORMAT_VERSION = '2'
REDACTED_VALUE = '[REDACTED]'
SENSITIVE_TEXT = re.compile(
    r"""(?ix)
    \bBearer\s+[^\s,;]+
    |\beyJ[\w-]+\.[\w-]+\.[\w-]+
    |\bSG-[A-Z2-9]{4}-[A-Z2-9]{4}\b
    |\bORBIT-ADMIN\b
    |\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b
    |\b(?:password|пароль|secret|token|api[_-]?key|access[_-]?code|код\s+доступа)
        ["']?\s*[:=]\s*(?:"[^"\r\n]*"|'[^'\r\n]*'|[^\s,;]+)
    """
)


def _redact_text(text: str) -> str:
    return SENSITIVE_TEXT.sub(REDACTED_VALUE, text)


def _utc_text(value: datetime | None) -> str:
    if value is None:
        return '-'
    return as_utc(value).isoformat(timespec='microseconds').replace('+00:00', 'Z')


def _header_text(value: object) -> str:
    return _redact_text(' '.join(str(value).splitlines()))


def _elapsed_ms(later: datetime, earlier: datetime) -> int:
    return max(0, int((as_utc(later) - as_utc(earlier)).total_seconds() * 1000))


def _duration_text(started_at: datetime, finished_at: datetime | None) -> str:
    if finished_at is None:
        return 'open'
    return f'{_elapsed_ms(finished_at, started_at)}ms'


def _payload_text(value: dict) -> str:
    # Only export typed metrics. Keys and free-form values may contain personal data.
    metrics = {key: value[key] for key in ('correct', 'accepted') if isinstance(value.get(key), bool)}
    return json.dumps(metrics, sort_keys=True) if metrics else REDACTED_VALUE


def _family_text(family: object) -> str:
    """Label rows of families that were removed from the content rotation.

    The export must stay readable for historical attempts whose family no
    longer exists in the registry.
    """

    text = _header_text(family)
    if str(family) not in FAMILIES:
        return f'{text} (retired)'
    return text


def _continuous_score(task: TaskInstance) -> float | None:
    evaluation = task.evaluation_state if isinstance(task.evaluation_state, dict) else {}
    value = evaluation.get('continuous_score')
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _learning_slopes(tasks: list[TaskInstance]) -> list[tuple[str, float | None]]:
    """Per-family OLS slope of continuous_score over the encounter index.

    A research export only (never part of season-one scoring): the slope
    is ``null`` while a family has fewer than two scored encounters.
    """

    scores_by_family: dict[str, list[float]] = {}
    for task in tasks:
        score = _continuous_score(task)
        if score is None:
            continue
        scores_by_family.setdefault(task.family, []).append(score)
    slopes: list[tuple[str, float | None]] = []
    for family in sorted(scores_by_family):
        scores = scores_by_family[family]
        if len(scores) < 2:
            slopes.append((family, None))
            continue
        count = len(scores)
        mean_x = (count + 1) / 2
        mean_y = sum(scores) / count
        covariance = sum((index - mean_x) * (score - mean_y) for index, score in enumerate(scores, start=1))
        variance = sum((index - mean_x) ** 2 for index in range(1, count + 1))
        slopes.append((family, covariance / variance))
    return slopes


def _task_lines(task: TaskInstance) -> list[str]:
    return [
        f'--- TASK ordinal={task.ordinal} ---',
        f'task_id: {task.id}',
        f'family: {_family_text(task.family)}',
        f'generator_version: {_header_text(task.generator_version)}',
        f'difficulty: {task.difficulty}',
        f'status: {task.status.value}',
        f'created_at_utc: {_utc_text(task.created_at)}',
        f'completed_at_utc: {_utc_text(task.completed_at)}',
        f'duration: {_duration_text(task.created_at, task.completed_at)}',
    ]


def _ai_summary_lines(tasks: list[TaskInstance]) -> list[str]:
    """Export aggregate usage without messages or provider-specific identifiers."""
    turns: list[tuple[TaskInstance, AiTurn]] = []
    for task in tasks:
        for turn in sorted(task.ai_turns, key=lambda item: item.sequence):
            turns.append((task, turn))
    turns.sort(key=lambda pair: (pair[1].created_at, pair[1].sequence))
    lines: list[str] = []
    completed = 0
    failed = 0
    total_input = 0
    total_output = 0
    latencies: list[int] = []
    tasks_with_ai: set[str] = set()
    for task, turn in turns:
        tasks_with_ai.add(task.id)
        if turn.status == AiTurnStatus.COMPLETED:
            completed += 1
        else:
            failed += 1
        total_input += turn.input_tokens or 0
        total_output += turn.output_tokens or 0
        if turn.latency_ms is not None:
            latencies.append(turn.latency_ms)

    flagged = sum(1 for _task, turn in turns if turn.provider == 'tripwire')
    lines.append('')
    lines.append('--- AI SUMMARY ---')
    lines.append(f'ai_turns_completed: {completed}')
    lines.append(f'ai_turns_failed: {failed}')
    lines.append(f'ai_messages_flagged: {flagged}')
    lines.append(f'ai_total_input_tokens: {total_input}')
    lines.append(f'ai_total_output_tokens: {total_output}')
    lines.append('ai_latency_avg_ms: ' + (str(round(sum(latencies) / len(latencies))) if latencies else '-'))
    lines.append('ai_latency_max_ms: ' + (str(max(latencies)) if latencies else '-'))
    lines.append(f'ai_tasks_with_dialogue: {len(tasks_with_ai)}')
    return lines


def _attempt_header_lines(attempt: Attempt, task_count: int, event_count: int) -> list[str]:
    return [
        f'=== ATTEMPT number={attempt.number} ===',
        f'attempt_id: {attempt.id}',
        f'status: {attempt.status.value}',
        f'started_at_utc: {_utc_text(attempt.started_at)}',
        f'deadline_at_utc: {_utc_text(attempt.deadline_at)}',
        f'finished_at_utc: {_utc_text(attempt.finished_at)}',
        f'duration: {_duration_text(attempt.started_at, attempt.finished_at)}',
        f'task_count: {task_count}',
        f'event_count: {event_count}',
    ]


def _task_section_lines(tasks: list[TaskInstance]) -> list[str]:
    if not tasks:
        return ['--- NO TASKS ---', '']
    lines: list[str] = []
    for task in tasks:
        lines.extend(_task_lines(task))
        lines.append('')
    return lines


def _learning_slope_lines(tasks: list[TaskInstance]) -> list[str]:
    slopes = _learning_slopes(tasks)
    if not slopes:
        return ['--- LEARNING SLOPES ---', '(no scored tasks)']
    return [
        '--- LEARNING SLOPES ---',
        *(
            f'learning_slope {_family_text(family)}: ' + ('null' if slope is None else f'{slope:+.4f}')
            for family, slope in slopes
        ),
    ]


def _event_line(
    attempt: Attempt, event: AttemptEvent, task: TaskInstance | None, previous_timestamp: datetime | None
) -> str:
    event_payload = event.payload if isinstance(event.payload, dict) else {}
    client_payload = event_payload.get('payload')
    if not isinstance(client_payload, dict):
        client_payload = {}
    client_timestamp = event_payload.get('client_timestamp')
    client_elapsed_ms = event_payload.get('client_elapsed_ms')
    client_sequence = client_payload.get('client_sequence')
    delta_previous = 0 if previous_timestamp is None else _elapsed_ms(event.created_at, previous_timestamp)
    task_elapsed = f'{_elapsed_ms(event.created_at, task.created_at)}ms' if task is not None else '-'
    return ' | '.join(
        (
            f'seq={event.sequence:06d}',
            f'utc={_utc_text(event.created_at)}',
            f't+attempt={_elapsed_ms(event.created_at, attempt.started_at)}ms',
            f'delta_previous={delta_previous}ms',
            f'client_utc={_header_text(client_timestamp) if client_timestamp else "-"}',
            (
                f'client_t+session={client_elapsed_ms}ms'
                if isinstance(client_elapsed_ms, int)
                else 'client_t+session=-'
            ),
            (f'client_seq={client_sequence}' if isinstance(client_sequence, int) else 'client_seq=-'),
            f'task_ordinal={task.ordinal if task is not None else "-"}',
            f'task_id={event.task_instance_id or "-"}',
            f't+task={task_elapsed}',
            f'type={_header_text(event.event_type)}',
            f'payload={_payload_text(event_payload)}',
        )
    )


def _event_timeline_lines(
    attempt: Attempt, events: list[AttemptEvent], tasks: list[TaskInstance]
) -> list[str]:
    tasks_by_id = {task.id: task for task in tasks}
    lines = ['--- EVENT TIMELINE ---']
    previous_timestamp: datetime | None = None
    for event in events:
        task = tasks_by_id.get(event.task_instance_id) if event.task_instance_id is not None else None
        lines.append(_event_line(attempt, event, task, previous_timestamp))
        previous_timestamp = event.created_at
    if not events:
        lines.append('(no events)')
    return lines


def _attempt_lines(attempt: Attempt) -> list[str]:
    tasks = sorted(attempt.tasks, key=lambda task: (task.ordinal, task.id))
    events = sorted(attempt.events, key=lambda event: (event.sequence, event.id))
    return [
        *_attempt_header_lines(attempt, len(tasks), len(events)),
        '',
        *_task_section_lines(tasks),
        *_learning_slope_lines(tasks),
        '',
        *_ai_summary_lines(tasks),
        '',
        *_event_timeline_lines(attempt, events, tasks),
    ]


def format_enrollment_telemetry(
    *, contest: Contest, enrollment: Enrollment, attempts: list[Attempt], generated_at: datetime | None = None
) -> str:
    ordered_attempts = sorted(attempts, key=lambda attempt: (attempt.number, attempt.id))
    lines = [
        'SIRIUS GATE PARTICIPANT TELEMETRY',
        f'format_version: {TELEMETRY_FORMAT_VERSION}',
        f'generated_at_utc: {_utc_text(generated_at or utc_now())}',
        f'contest_id: {contest.id}',
        f'enrollment_id: {enrollment.id}',
        f'attempt_count: {len(ordered_attempts)}',
        '',
    ]
    if not ordered_attempts:
        lines.append('=== NO ATTEMPTS ===')
    else:
        for index, attempt in enumerate(ordered_attempts):
            if index:
                lines.append('')
            lines.extend(_attempt_lines(attempt))
    return '\n'.join(lines) + '\n'
