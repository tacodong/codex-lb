"""Local, non-retrying request to the dispatcher. Never forward a dashboard session."""

import asyncio
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.core.auth.dashboard_access import DashboardPrincipal
from app.core.auth.dashboard_mode import DashboardAuthMode
from app.core.exceptions import DashboardPermissionError
from app.modules.dashboard.cloud_compute import Alias

SOCKET = Path("/run/cloud-enrollment/dispatcher.sock")
Handle = Annotated[str, Field(pattern="^[a-f0-9]{64}$")]


class Start(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["connect", "reconnect"]
    alias: Alias
    workspace: Alias


class Follow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["poll", "cancel"]
    handle: Handle


class Progress(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: Literal["pending", "busy", "expired", "cancelled", "registered", "failed", "unavailable"]
    handle: Handle | None = None
    code: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9-]{4,32}$")


async def exchange(operation: Start | Follow, principal: DashboardPrincipal) -> Progress:
    identity = principal.user_id or principal.actor
    if not identity or principal.auth_mode == DashboardAuthMode.DISABLED:
        raise DashboardPermissionError("Sign in with a named dashboard account to enroll.")
    source = "user" if principal.user_id else "actor"
    owner = hashlib.sha256(f"{principal.auth_mode}:{source}:{identity}".encode()).hexdigest()

    payload = json.dumps({**operation.model_dump(), "owner": owner}).encode() + b"\n"
    try:
        async with asyncio.timeout(27):
            reader, writer = await asyncio.open_unix_connection(SOCKET, limit=1024)
            try:
                writer.write(payload)
                await writer.drain()
                result = Progress.model_validate_json(await reader.readline())
            finally:
                writer.close()
                await writer.wait_closed()
        if isinstance(operation, Start) and result.state == "pending":
            if result.handle and result.code:
                return result
            return Progress(state="unavailable")
        return Progress(state=result.state)
    except (OSError, ValueError):
        return Progress(state="unavailable")
