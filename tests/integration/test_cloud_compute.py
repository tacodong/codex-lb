import pytest

pytestmark = pytest.mark.integration


async def test_cloud_compute_disabled_without_schema(async_client, db_setup):
    response = await async_client.get("/api/dashboard/cloud-compute")
    assert response.status_code == 200
    assert response.json() == {"status": "disabled", "checked": None, "accounts": [], "jobs": []}


async def test_cloud_read_is_scoped_and_fails_closed():
    from unittest.mock import AsyncMock, MagicMock

    from sqlalchemy.exc import SQLAlchemyError

    from app.modules.dashboard.cloud_compute import read_cloud_status

    session = MagicMock()
    session.get_bind.return_value.dialect.name = "postgresql"
    session.scalar = AsyncMock(return_value=True)
    session.execute = AsyncMock(side_effect=[None, MagicMock(one_or_none=lambda: None)])
    scope = session.begin_nested.return_value.__aenter__.return_value
    assert (await read_cloud_status(session)).status == "unavailable"
    assert [str(call.args[0]) for call in session.execute.await_args_list] == [
        "SET LOCAL ROLE cloud_compute_reader",
        "SELECT checked, accounts, jobs FROM cloud_compute.dashboard",
    ]
    scope.rollback.assert_awaited_once()
    session.execute = AsyncMock(side_effect=SQLAlchemyError("access denied"))
    assert (await read_cloud_status(session)).status == "unavailable"
    assert session.execute.await_count == 1


async def test_enrollment_requires_identity_and_checks_browser_origin(async_client, db_setup):
    path = "/api/dashboard/cloud-compute/enrollment"
    body = {"action": "connect", "alias": "signin-lb-abc", "workspace": "ws-test"}
    assert (await async_client.post(path, json=body)).status_code == 403
    assert (await async_client.post(path, json=body, headers={"Sec-Fetch-Site": "cross-site"})).status_code == 403
    assert (await async_client.post(path, json={**body, "owner": "override"})).status_code == 422


async def test_device_api_socket_contract(app_instance, async_client, tmp_path, monkeypatch):
    import asyncio
    import json
    from pathlib import Path

    from app.core.auth.dashboard_access import Permission, admin_principal
    from app.core.auth.dashboard_mode import DashboardAuthMode
    from app.core.auth.dependencies import require_dashboard_permission
    from app.modules.dashboard import cloud_enrollment

    monkeypatch.chdir(tmp_path)
    path = Path("device.sock")
    monkeypatch.setattr(cloud_enrollment, "SOCKET", path)
    actor = admin_principal(auth_mode=DashboardAuthMode.TRUSTED_HEADER, actor="test-manager")
    gate = require_dashboard_permission(Permission.ACCOUNTS_WRITE)
    monkeypatch.setitem(app_instance.dependency_overrides, gate, lambda: actor)
    url = "/api/dashboard/cloud-compute/enrollment"
    body = {"action": "connect", "alias": "signin-lb-abc", "workspace": "ws-test"}
    calls = []

    async def broker(reader, writer):
        request = json.loads(await reader.readline())
        calls.append(request)
        result = {"state": "pending", "code": "TEST", "handle": "a" * 64}
        if request["action"] == "cancel":
            result = {"state": "failed", "unexpected": "sensitive"}
        writer.write(json.dumps(result).encode() + b"\n")
        await writer.drain()
        writer.close()

    async with await asyncio.start_unix_server(broker, path):
        started = await async_client.post(url, json=body)
        assert started.headers["cache-control"] == "no-store"
        assert started.json() == {"state": "pending", "code": "TEST", "handle": "a" * 64}
        follow = {"action": "poll", "handle": "a" * 64}
        assert (await async_client.post(url, json=follow)).json() == {"state": "pending"}
        assert (await async_client.post(url, json={**follow, "action": "cancel"})).json() == {"state": "unavailable"}
    assert len(calls) == 3
    assert len(calls[0]["owner"]) == 64
    assert calls[0]["owner"] == calls[1]["owner"]
    assert (await async_client.post(url, json=body)).json() == {"state": "unavailable"}


async def test_cloud_labels_are_derived_only_from_unambiguous_lb_metadata():
    import hashlib
    from unittest.mock import AsyncMock

    from app.modules.dashboard.cloud_compute import CloudStatus, Seat, label_accounts

    digest = hashlib.sha256(b'["test-user", "test-workspace"]').hexdigest()
    seat = Seat.model_validate(
        {
            "alias": "original",
            "workspace": "ws-1",
            "plan": "team",
            "identity": "lb-" + digest[:12],
            "slots": 1,
            "busy": 0,
            "workloads": [],
            "state": "ready",
            "accountLabel": "untrusted",
            "reauthAccountId": "spoof",
            "lbStatus": "reauth_required",
        }
    )
    snapshot = CloudStatus(status="current", accounts=[seat])
    from app.db.models import AccountStatus

    row = (
        "test-user",
        "test-workspace",
        "Example",
        "test@example.invalid",
        "Test workspace",
        "chosen",
        AccountStatus.REAUTH_REQUIRED,
    )
    assert seat.account_label is None and seat.reauth_account_id is None and seat.lb_status is None
    session = AsyncMock()
    session.execute.return_value = [row, row]
    await label_accounts(session, snapshot)
    assert seat.account_label is None and seat.reauth_account_id is None and seat.lb_status is None
    session.execute.return_value = [row]
    await label_accounts(session, snapshot)
    wire = seat.model_dump(by_alias=True)
    assert wire["accountLabel"] == "Example" and wire["workspaceLabel"] == "Test workspace"
    assert "identity" not in wire and "email" not in wire
    assert wire["lbStatus"] == "reauth_required" and wire["reauthAccountId"] == "chosen"
    session.execute.return_value = [(*row[:-1], AccountStatus.RATE_LIMITED)]
    await label_accounts(session, snapshot)
    assert seat.reauth_account_id is None and seat.lb_status == AccountStatus.RATE_LIMITED


async def test_retired_runner_keeps_capacity_readable():
    from datetime import UTC, datetime
    from types import SimpleNamespace
    from unittest.mock import AsyncMock, MagicMock

    from app.modules.dashboard.cloud_compute import read_cloud_status

    now = datetime.now(UTC)
    job: dict[str, object] = dict(
        id="runner-1",
        workload="ci",
        revision="a" * 40,
        seat="build",
        state="retired",
        thread=None,
        created=now,
        started=now,
        finished=now,
        receipt=None,
    )
    seat = dict(alias="build", workspace="team", plan="team", slots=1, busy=0, state="ready", workloads=["ci"])
    row = SimpleNamespace(checked=now, accounts=[seat], jobs=[job])
    session = MagicMock()
    session.get_bind.return_value.dialect.name = "postgresql"
    session.scalar = AsyncMock(return_value=True)
    result = MagicMock(one_or_none=lambda: row)
    session.execute = AsyncMock(side_effect=[None, result] * 5)
    snapshot = await read_cloud_status(session)
    assert snapshot.status == "current"
    assert snapshot.jobs[0].state == "retired"
    assert snapshot.accounts[0].alias == "build"
    job.update(workload="agent-task", thread="01234567-1234-4234-8234-012345678901", state="reported")
    private = await read_cloud_status(session)
    assert private.jobs[0].thread is None and private.jobs[0].receipt is None
    counts = dict(exit=1, seconds=2.5, tests=6, skipped=1, failed=1)
    job["receipt"] = counts | {"revision": "a" * 40, "note": "private"}
    private = await read_cloud_status(session)
    assert private.jobs[0].thread is None
    assert private.jobs[0].model_dump()["receipt"] == counts
    job.update(state="unknown", receipt={"reason": "private", "recovery": "attempted"})
    noted = await read_cloud_status(session)
    assert noted.status == "current" and noted.jobs[0].receipt is None
    job["state"] = "unexpected"
    assert (await read_cloud_status(session)).status == "unavailable"
