import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import TypeVar

from sqlalchemy.exc import InterfaceError, OperationalError, TimeoutError

from app.repositories.generation_lease import (
    LEASE_DURATION_SECONDS,
    renew_lease,
)

from app.core.exceptions import LeaseRenewalError, LeaseLostError

logger = logging.getLogger(__name__)

HEARTBEAT_INTERVAL_SECONDS = 30
LEASE_CLOCK_SKEW_MARGIN_SECONDS = 10
MAX_RENEWAL_RETRIES = 5
MAX_RENEWAL_CALL_SECONDS = 10
_TRANSIENT_DATABASE_ERRORS = (
    OperationalError,
    InterfaceError,
    TimeoutError,
    asyncio.TimeoutError,
)

ResultT = TypeVar("ResultT")




def _lease_deadline(lease_expires_at: str) -> float:
    expires_at = datetime.fromisoformat(lease_expires_at)
    
    if expires_at.tzinfo is None:
        raise ValueError("Lease expiration timestamp must include a timezone")

    remaining = (
        expires_at.astimezone(timezone.utc) - datetime.now(timezone.utc)
    ).total_seconds()
    loop = asyncio.get_running_loop()
    return loop.time() + max(0, remaining - LEASE_CLOCK_SKEW_MARGIN_SECONDS)


async def _renew_lease_with_retry(
    generation_id: str,
    worker_run_id: str,
    lease_token: str,
    lease_deadline: float,
) -> float:
    loop = asyncio.get_running_loop()
    for attempt in range(MAX_RENEWAL_RETRIES + 1):
        request_started = loop.time()
        remaining = lease_deadline - request_started
        timeout = min(MAX_RENEWAL_CALL_SECONDS, max(0.1, remaining))
        try:
            renewed = await asyncio.wait_for(
                renew_lease(generation_id, worker_run_id, lease_token),
                timeout=timeout,
            )
        except _TRANSIENT_DATABASE_ERRORS as error:
            remaining = lease_deadline - loop.time()
            delay = 2**attempt
            if attempt == MAX_RENEWAL_RETRIES or delay >= remaining:
                raise LeaseRenewalError(
                    f"Could not renew the lease for generation {generation_id}"
                ) from error
            logger.warning(
                "Transient database error (%s) renewing generation lease; "
                "retry %d/%d",
                type(error).__name__,
                attempt + 1,
                MAX_RENEWAL_RETRIES,
            )
            await asyncio.sleep(delay)
            continue

        if not renewed:
            raise LeaseLostError(
                f"Worker no longer owns generation {generation_id}"
            )
        return (
            request_started
            + LEASE_DURATION_SECONDS
            - LEASE_CLOCK_SKEW_MARGIN_SECONDS
        )

    raise LeaseRenewalError(
        f"Could not renew the lease for generation {generation_id}"
    )


async def _heartbeat_loop(
    generation_id: str,
    worker_run_id: str,
    lease_token: str,
    stop_event: asyncio.Event,
    lease_deadline: float,
) -> None:
    while True:
        try:
            await asyncio.wait_for(
                stop_event.wait(),
                timeout=HEARTBEAT_INTERVAL_SECONDS,
            )
            return
        except asyncio.TimeoutError:
            pass

        lease_deadline = await _renew_lease_with_retry(
            generation_id,
            worker_run_id,
            lease_token,
            lease_deadline,
        )


async def run_with_heartbeat(
    generation_id: str,
    worker_run_id: str,
    lease_token: str,
    lease_expires_at: str,
    operation: Callable[[], Awaitable[ResultT]],
) -> ResultT:
    lease_deadline = _lease_deadline(lease_expires_at)
    lease_deadline = await _renew_lease_with_retry(
        generation_id,
        worker_run_id,
        lease_token,
        lease_deadline,
    )

    stop_event = asyncio.Event()
    heartbeat_task = asyncio.create_task(
        _heartbeat_loop(
            generation_id,
            worker_run_id,
            lease_token,
            stop_event,
            lease_deadline,
        )
    )
    operation_task = asyncio.create_task(operation())

    try:
        done, _ = await asyncio.wait(
            (operation_task, heartbeat_task),
            return_when=asyncio.FIRST_COMPLETED,
        )
        if operation_task in done:
            return await operation_task

        await heartbeat_task
        raise LeaseLostError(
            f"Heartbeat stopped before generation {generation_id} completed"
        )
    finally:
        stop_event.set()
        if not heartbeat_task.done():
            heartbeat_task.cancel()
        if not operation_task.done():
            operation_task.cancel()
        await asyncio.gather(
            heartbeat_task,
            operation_task,
            return_exceptions=True,
        )
