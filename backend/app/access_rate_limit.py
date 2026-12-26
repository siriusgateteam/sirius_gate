import time

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session

from .models import LoginBucket


def insert_for(session: Session):
    return sqlite_insert if session.get_bind().dialect.name == 'sqlite' else pg_insert


class AccessRateLimiter:
    """Reserve a slot atomically across workers sharing SQLite or PostgreSQL."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds

    def reserve(self, session: Session, source: str) -> tuple[int | None, int | None]:
        now = int(time.time())
        expiry = now + self.window_seconds
        bucket = LoginBucket
        session.execute(delete(bucket).where(bucket.expires_at <= now))
        statement = insert_for(session)(bucket).values(source=source, expires_at=expiry, attempts=1)
        statement = statement.on_conflict_do_update(
            index_elements=[bucket.source],
            set_={'attempts': bucket.attempts + 1},
            where=bucket.attempts < self.limit,
        ).returning(bucket.expires_at)
        accepted = session.scalar(statement)
        if accepted is None:
            row = session.get(bucket, source)
            delay = max(1, row.expires_at - now) if row else 1
        else:
            delay = None
        session.commit()
        return delay, accepted
