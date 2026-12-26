import hmac
import time

from fastapi import APIRouter, Request, status
from sqlalchemy import delete, select, update
from sqlalchemy.orm import joinedload

from ..access_codes import expire_code_if_needed
from ..access_rate_limit import insert_for
from ..dependencies import SessionDependency, SettingsDependency, TokenClaimsDependency, api_error
from ..models import (
    AccessCode,
    AccessCodeStatus,
    ContestStatus,
    Enrollment,
    LoginBucket,
    RevokedToken,
    utc_now,
)
from ..schemas import AccessRedeemRequest, AccessRedeemResponse
from ..security import hash_access_code, issue_bearer_token, normalize_code

router = APIRouter()


def _invalid_code():
    return api_error(status.HTTP_401_UNAUTHORIZED, 'INVALID_ACCESS_CODE', 'Код не найден, отозван или истёк.')


def _release_slot(session: SessionDependency, source: str, expiry: int | None) -> None:
    session.execute(
        update(LoginBucket)
        .where(LoginBucket.source == source, LoginBucket.expires_at == expiry, LoginBucket.attempts > 0)
        .values(attempts=LoginBucket.attempts - 1)
    )
    session.commit()


@router.post('/access/logout', status_code=204)
def logout(claims: TokenClaimsDependency, session: SessionDependency):
    session.execute(delete(RevokedToken).where(RevokedToken.expires_at <= int(time.time())))
    session.execute(
        insert_for(session)(RevokedToken)
        .values(jti=claims['jti'], expires_at=claims['exp'])
        .on_conflict_do_nothing()
    )
    session.commit()


@router.post('/access/redeem', response_model=AccessRedeemResponse)
def redeem_access(
    payload: AccessRedeemRequest, request: Request, session: SessionDependency, settings: SettingsDependency
) -> AccessRedeemResponse:
    host = request.client.host if request.client else 'unknown'
    source = hash_access_code('login:' + host, settings)
    retry_after, expiry = request.app.state.access_rate_limiter.reserve(session, source)
    if retry_after is not None:
        error = api_error(
            status.HTTP_429_TOO_MANY_REQUESTS, 'ACCESS_RATE_LIMIT', 'Слишком много попыток входа.'
        )
        error.headers = {'Retry-After': str(retry_after)}
        raise error
    code = normalize_code(payload.code)
    organizer_code = normalize_code(settings.organizer_code)
    if hmac.compare_digest(code.encode('utf-8'), organizer_code.encode('utf-8')):
        token, expires_at = issue_bearer_token(settings=settings, role='organizer', subject='organizer')
        _release_slot(session, source, expiry)
        return AccessRedeemResponse(access_token=token, role='organizer', expires_at=expires_at)

    access_code = session.scalar(
        select(AccessCode)
        .options(
            joinedload(AccessCode.enrollment).joinedload(Enrollment.contest),
            joinedload(AccessCode.enrollment).joinedload(Enrollment.participant),
        )
        .where(AccessCode.lookup_hash == hash_access_code(code, settings))
    )
    if access_code is None or access_code.status != AccessCodeStatus.ACTIVE:
        raise _invalid_code()
    now = utc_now()
    if expire_code_if_needed(access_code, now):
        session.commit()
        raise _invalid_code()

    enrollment = access_code.enrollment
    if enrollment.contest.status != ContestStatus.PUBLISHED:
        raise api_error(status.HTTP_403_FORBIDDEN, 'CONTEST_NOT_PUBLISHED', 'Контест ещё не опубликован.')
    if access_code.redeemed_at is None:
        access_code.redeemed_at = now
        session.commit()

    token, expires_at = issue_bearer_token(
        settings=settings,
        role='participant',
        subject=enrollment.participant_id,
        additional_claims={
            'enrollment_id': enrollment.id,
            'contest_id': enrollment.contest_id,
            'access_code_id': access_code.id,
        },
        not_after=access_code.expires_at,
    )
    _release_slot(session, source, expiry)
    return AccessRedeemResponse(access_token=token, role='participant', expires_at=expires_at)
