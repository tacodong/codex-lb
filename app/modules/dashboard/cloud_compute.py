"""Optional projection owned by the external compute service. No execution rights."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, Field, ValidationError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.shared.schemas import DashboardModel

Alias = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]
Percent = Annotated[float, Field(ge=0, le=100)]


class Window(DashboardModel):
    minutes: int | None
    remaining: Percent
    reset: AwareDatetime | None


class Seat(DashboardModel):
    alias: Alias
    workspace: Alias
    plan: str = Field(pattern=r"^[a-z0-9_-]{1,64}$")
    slots: int = Field(gt=0)
    busy: int = Field(ge=0)
    state: Literal["ready", "limited", "unavailable", "mismatch"]
    workloads: list[Alias]
    windows: list[Window] = Field(default_factory=list)


class Result(DashboardModel):
    exit: int
    seconds: float = Field(ge=0, allow_inf_nan=False)
    tests: int
    skipped: int
    failed: int


class Job(DashboardModel):
    id: Alias
    workload: Alias
    revision: str = Field(pattern="^[0-9a-f]{40}$")
    seat: Alias | None
    state: Literal["queued", "running", "blocked", "unknown", "reported", "verified", "failed", "cancelled"]
    thread: UUID | None
    created: AwareDatetime
    started: AwareDatetime | None
    finished: AwareDatetime | None
    receipt: Result | None


class CloudStatus(DashboardModel):
    status: Literal["disabled", "unavailable", "stale", "current"]
    checked: AwareDatetime | None = None
    accounts: list[Seat] = Field(default_factory=list)
    jobs: list[Job] = Field(default_factory=list)


async def read_cloud_status(session: AsyncSession) -> CloudStatus:
    if session.get_bind().dialect.name != "postgresql":
        return CloudStatus(status="disabled")
    try:
        if not await session.scalar(text("SELECT to_regnamespace('cloud_compute') IS NOT NULL")):
            return CloudStatus(status="disabled")
        async with session.begin_nested() as scope:
            # The existing application connection may also own unrelated tables.
            # Limit this read, then restore the caller's exact role via the savepoint.
            await session.execute(text("SET LOCAL ROLE cloud_compute_reader"))
            row = (
                await session.execute(text("SELECT checked, accounts, jobs FROM cloud_compute.dashboard"))
            ).one_or_none()
            await scope.rollback()
        if row is not None:
            age = datetime.now(UTC) - row.checked
            return CloudStatus(
                status="current" if timedelta() <= age < timedelta(minutes=2) else "stale",
                checked=row.checked,
                accounts=row.accounts,
                jobs=row.jobs,
            )
    except (SQLAlchemyError, ValidationError, TypeError):
        # Never pass database errors or unvalidated payloads to the client.
        pass
    return CloudStatus(status="unavailable")
