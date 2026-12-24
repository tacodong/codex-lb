"""Read-only status client for an optional external compute companion. No execution rights."""

from __future__ import annotations

import logging
from ipaddress import ip_address
from typing import Annotated, Literal
from urllib.parse import urlsplit

import aiohttp
from pydantic import AwareDatetime, BaseModel, Field

from app.core.clients.http import lease_http_session
from app.core.config.settings import get_settings
from app.modules.dashboard.cloud_compute import (
    Alias,
    CloudStatus,
    Job,
    JobState,
    Result,
    Seat,
    SeatState,
    Window,
    freshness,
)

logger = logging.getLogger(__name__)

_TIMEOUT_SECONDS = 3
_MAX_BODY_BYTES = 2 * 1024 * 1024
_WORKLOADS = {"task": "agent-task", "runner": "github-runner"}


class _Account(BaseModel):
    alias: Alias
    state: SeatState
    plan: Annotated[str, Field(pattern=r"^[a-z0-9_-]{1,64}$")] | None
    slots: int = Field(ge=0)
    busy: int = Field(ge=0)
    windows: list[Window]


class _Job(BaseModel):
    id: Alias
    kind: Literal["task", "runner"]
    account: Alias | None
    state: JobState
    created: AwareDatetime
    started: AwareDatetime | None
    finished: AwareDatetime | None
    receipt: Result | None


class _Payload(BaseModel):
    """Version 1 of the wire contract. Unknown fields are dropped, never forwarded."""

    schema_version: Literal[1]
    checked: AwareDatetime | None
    accounts: list[_Account]
    jobs: list[_Job]


def companion_configured() -> bool:
    return get_settings().compute_companion_url is not None


def _status_url(base: str) -> str:
    """The endpoint for ``base``, refusing any URL that would expose the token in transit."""
    parts = urlsplit(base)
    host = parts.hostname or ""
    try:
        loopback = ip_address(host).is_loopback
    except ValueError:
        loopback = host == "localhost"
    if (
        not host
        or parts.scheme not in {"http", "https"}
        or (parts.scheme == "http" and not loopback)
        or parts.username is not None
        or parts.password is not None
        or parts.query
        or parts.fragment
    ):
        raise ValueError("unsupported companion URL")
    return base.rstrip("/") + "/v1/status"


async def _fetch() -> _Payload:
    settings = get_settings()
    base, token = settings.compute_companion_url, settings.compute_companion_token
    if base is None or token is None:
        raise ValueError("incomplete companion configuration")
    async with lease_http_session() as session:
        async with session.get(
            _status_url(base),
            headers={"Accept": "application/json", "Authorization": f"Bearer {token.get_secret_value()}"},
            allow_redirects=False,
            timeout=aiohttp.ClientTimeout(total=_TIMEOUT_SECONDS),
        ) as response:
            if response.status != 200:
                raise ValueError("unexpected companion response status")
            body = bytearray()
            async for chunk in response.content.iter_chunked(64 * 1024):
                body += chunk
                if len(body) > _MAX_BODY_BYTES:
                    raise ValueError("oversized companion response")
    return _Payload.model_validate_json(bytes(body), strict=True)


async def read_companion_status() -> CloudStatus:
    try:
        payload = await _fetch()
    except Exception as exc:
        # The message can carry the URL, the token or remote text: log the type only.
        logger.warning("Compute companion status is unavailable (%s)", type(exc).__name__)
        return CloudStatus(status="unavailable")
    if payload.checked is None:
        return CloudStatus(status="unavailable")
    return CloudStatus(
        status=freshness(payload.checked),
        checked=payload.checked,
        accounts=[
            Seat(
                alias=account.alias,
                workspace=None,
                plan=account.plan,
                slots=account.slots,
                busy=account.busy,
                state=account.state,
                workloads=[],
                windows=account.windows,
            )
            for account in payload.accounts
        ],
        jobs=[
            Job(
                id=job.id,
                workload=_WORKLOADS[job.kind],
                revision=None,
                seat=job.account,
                state=job.state,
                thread=None,
                created=job.created,
                started=job.started,
                finished=job.finished,
                receipt=job.receipt,
            )
            for job in payload.jobs
        ],
    )
