"""Optional projection owned by the external compute service. No execution rights."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BeforeValidator, Field, PrivateAttr, ValidationError, computed_field
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Account, AccountStatus
from app.modules.shared.schemas import DashboardModel

Alias = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9-]{0,62}$")]
Percent = Annotated[float, Field(ge=0, le=100)]
SeatState = Literal["ready", "limited", "unavailable", "mismatch"]
JobState = Literal["queued", "running", "blocked", "unknown", "reported", "verified", "failed", "cancelled", "retired"]


class Window(DashboardModel):
    minutes: int | None
    remaining: Percent
    reset: AwareDatetime | None


class Seat(DashboardModel):
    alias: Alias
    identity: Alias | None = Field(default=None, exclude=True)
    enrollment: Literal["connect", "reconnect", "held"] | None = None
    qualified: bool | None = None
    _labels: tuple[str, str | None, str, AccountStatus] | None = PrivateAttr(default=None)

    @computed_field
    @property
    def account_label(self) -> str | None:
        return self._labels[0] if self._labels else None

    @computed_field
    @property
    def workspace_label(self) -> str | None:
        return self._labels[1] if self._labels else None

    @computed_field
    @property
    def lb_status(self) -> AccountStatus | None:
        return self._labels[3] if self._labels else None

    @computed_field
    @property
    def reauth_account_id(self) -> str | None:
        return self._labels[2] if self._labels and self.lb_status == AccountStatus.REAUTH_REQUIRED else None

    # The database source always supplies workspace, plan and at least one slot.
    # A companion may omit them, so ``read_cloud_status`` enforces that itself.
    workspace: Alias | None
    plan: str | None = Field(pattern=r"^[a-z0-9_-]{1,64}$")
    slots: int = Field(ge=0)
    busy: int = Field(ge=0)
    state: SeatState
    workloads: list[Alias]
    windows: list[Window] = Field(default_factory=list)


class Result(DashboardModel):
    exit: int
    seconds: float = Field(ge=0, allow_inf_nan=False)
    tests: int
    skipped: int
    failed: int


def _complete_result(value: object) -> object:
    """Dispatchers also keep recovery notes in this field. Those are not a result."""
    return None if isinstance(value, dict) and not Result.model_fields.keys() <= value.keys() else value


class Job(DashboardModel):
    id: Alias
    workload: Alias
    revision: str | None = Field(pattern="^[0-9a-f]{40}$")
    seat: Alias | None
    state: JobState
    thread: UUID | None
    created: AwareDatetime
    started: AwareDatetime | None
    finished: AwareDatetime | None
    receipt: Annotated[Result | None, BeforeValidator(_complete_result)]


class CloudStatus(DashboardModel):
    status: Literal["disabled", "unavailable", "stale", "current"]
    checked: AwareDatetime | None = None
    accounts: list[Seat] = Field(default_factory=list)
    jobs: list[Job] = Field(default_factory=list)


def freshness(checked: datetime) -> Literal["current", "stale"]:
    return "current" if timedelta() <= datetime.now(UTC) - checked < timedelta(minutes=2) else "stale"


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
            snapshot = CloudStatus(
                status=freshness(row.checked),
                checked=row.checked,
                accounts=row.accounts,
                jobs=row.jobs,
            )
            if any(s.workspace is None or s.plan is None or not s.slots for s in snapshot.accounts) or any(
                job.revision is None for job in snapshot.jobs
            ):
                return CloudStatus(status="unavailable")
            for job in snapshot.jobs:
                if job.workload == "agent-task":
                    job.thread = None
            return snapshot
    except (SQLAlchemyError, ValidationError, TypeError):
        # Never pass database errors or unvalidated payloads to the client.
        pass
    return CloudStatus(status="unavailable")


async def label_accounts(session: AsyncSession, snapshot: CloudStatus) -> None:
    """Resolve opaque seats using account metadata only after leaving the reader role."""
    if not any(seat.identity for seat in snapshot.accounts):
        return
    rows = await session.execute(
        select(
            Account.chatgpt_user_id,
            Account.chatgpt_account_id,
            Account.alias,
            Account.email,
            Account.workspace_label,
            Account.id,
            Account.status,
        )
    )
    labels: dict[str, tuple[str, str | None, str, AccountStatus] | None] = {}
    for user, workspace, alias, email, label, account_id, status in rows:
        if user and workspace:
            digest = hashlib.sha256(json.dumps([user, workspace]).encode()).hexdigest()
            key = "lb-" + digest[:12]
            labels[key] = None if key in labels else (alias or email, label, account_id, status)
    for seat in snapshot.accounts:
        match = labels.get(seat.identity or "")
        seat._labels = match
