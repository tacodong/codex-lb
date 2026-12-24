from __future__ import annotations

import asyncio
import json
import logging
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import MagicMock

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer
from pydantic import SecretStr

from app.core.auth.dashboard_access import Permission, admin_principal
from app.core.auth.dashboard_mode import DashboardAuthMode
from app.core.auth.dependencies import require_dashboard_permission
from app.core.config.settings import Settings, get_settings
from app.dependencies import DashboardContext, get_dashboard_context
from app.modules.dashboard import cloud_enrollment, compute_companion

pytestmark = pytest.mark.integration

PATH = "/api/dashboard/cloud-compute"
TOKEN = "companion-test-token"
UNAVAILABLE = {"status": "unavailable", "checked": None, "accounts": [], "jobs": []}


def _payload(**changes) -> dict:
    now = datetime.now(UTC).isoformat()
    return {
        "schema_version": 1,
        "checked": now,
        "accounts": [
            {
                "alias": "builder",
                "state": "ready",
                "plan": None,
                "slots": 0,
                "busy": 0,
                "windows": [{"minutes": None, "remaining": 61.5, "reset": None}],
            }
        ],
        "jobs": [
            {
                "id": "runner-1",
                "kind": "runner",
                "account": "builder",
                "state": "verified",
                "created": now,
                "started": now,
                "finished": now,
                "receipt": {"exit": 0, "seconds": 3, "tests": 5, "skipped": 1, "failed": 0},
            },
            {
                "id": "task-1",
                "kind": "task",
                "account": None,
                "state": "queued",
                "created": now,
                "started": None,
                "finished": None,
                "receipt": None,
            },
        ],
        **changes,
    }


@pytest.fixture
def configure(monkeypatch):
    # Loopback must reach the local server even when the developer has a proxy set.
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")

    def apply(url: str | None, token: str | None = TOKEN) -> None:
        monkeypatch.setattr(get_settings(), "compute_companion_url", url)
        monkeypatch.setattr(get_settings(), "compute_companion_token", SecretStr(token) if token else None)

    return apply


@asynccontextmanager
async def _companion(configure, respond):
    """Serve ``respond`` as the companion and yield the requests it received."""
    requests: list[web.Request] = []

    async def handle(request: web.Request) -> web.StreamResponse:
        requests.append(request)
        if request.headers.get("Authorization") != f"Bearer {TOKEN}":
            return web.Response(status=401)
        return await respond(request)

    app = web.Application()
    app.router.add_route("*", "/{path:.*}", handle)
    async with TestServer(app, host="127.0.0.1") as server:
        configure(str(server.make_url("/")))
        yield requests


def _json(body: dict):
    async def respond(_request):
        return web.json_response(body)

    return respond


async def test_unset_companion_makes_no_request(async_client, db_setup, monkeypatch):
    assert get_settings().compute_companion_url is None
    fetch = MagicMock(side_effect=AssertionError("unexpected companion request"))
    monkeypatch.setattr(compute_companion, "_fetch", fetch)
    response = await async_client.get(PATH)
    assert response.json() == {"status": "disabled", "checked": None, "accounts": [], "jobs": []}
    fetch.assert_not_called()


def test_blank_settings_are_unset_and_the_token_is_masked():
    blank = Settings.model_validate({"compute_companion_url": " ", "compute_companion_token": ""})
    assert blank.compute_companion_url is None and blank.compute_companion_token is None
    assert TOKEN not in repr(Settings.model_validate({"compute_companion_token": TOKEN}))


async def test_companion_status_is_mapped_without_private_or_unknown_fields(async_client, db_setup, configure):
    body = _payload(extra="private-extra")
    body["accounts"][0].update(accountLabel="private-extra", identity="lb-private", enrollment="connect")
    body["jobs"][0].update(prompt="private-extra", receipt={**body["jobs"][0]["receipt"], "log": "private-extra"})
    async with _companion(configure, _json(body)) as requests:
        # The suite's database is SQLite unless CI selects PostgreSQL.
        response = await async_client.get(PATH)
    assert response.status_code == 200
    assert [(request.method, request.path) for request in requests] == [("GET", "/v1/status")]
    data = response.json()
    assert data["status"] == "current"
    seat = data["accounts"][0]
    assert (seat["alias"], seat["state"], seat["slots"], seat["busy"]) == ("builder", "ready", 0, 0)
    assert seat["windows"] == [{"minutes": None, "remaining": 61.5, "reset": None}]
    for name in ("workspace", "plan", "enrollment", "accountLabel", "lbStatus", "reauthAccountId"):
        assert seat[name] is None
    runner, task = data["jobs"]
    assert (runner["workload"], runner["seat"], runner["revision"]) == ("github-runner", "builder", None)
    assert runner["receipt"] == {"exit": 0, "seconds": 3.0, "tests": 5, "skipped": 1, "failed": 0}
    assert (task["workload"], task["seat"], task["thread"]) == ("agent-task", None, None)
    for private in ("private-extra", "lb-private", TOKEN, "127.0.0.1"):
        assert private not in response.text


@pytest.mark.parametrize(
    ("age", "status"),
    [(timedelta(seconds=90), "current"), (timedelta(minutes=2), "stale"), (timedelta(minutes=-5), "stale")],
)
async def test_companion_freshness(async_client, db_setup, configure, age, status):
    body = _payload(checked=(datetime.now(UTC) - age).isoformat())
    async with _companion(configure, _json(body)):
        data = (await async_client.get(PATH)).json()
    assert data["status"] == status and len(data["accounts"]) == 1


def _without(name: str) -> dict:
    body = _payload()
    del body[name]
    return body


def _account(**changes) -> dict:
    body = _payload()
    body["accounts"][0].update(changes)
    return body


def _job(**changes) -> dict:
    body = _payload()
    body["jobs"][0].update(changes)
    return body


@pytest.mark.parametrize(
    "body",
    [
        _payload(checked=None),
        _payload(checked="2026-01-01T00:00:00"),
        _payload(schema_version=2),
        _payload(schema_version="1"),
        _without("schema_version"),
        _without("jobs"),
        _account(state="private-state"),
        _account(alias="Private Alias"),
        _account(slots=-1),
        _account(slots="1"),
        _account(windows=[{"minutes": 300, "remaining": 101, "reset": None}]),
        _account(windows=[{"minutes": 300, "remaining": float("nan"), "reset": None}]),
        _job(kind="other"),
        _job(state="private-state"),
        _job(receipt={"exit": 0}),
    ],
)
async def test_unsupported_documents_are_unavailable(async_client, db_setup, configure, body):
    async with _companion(configure, _json(body)) as requests:
        response = await async_client.get(PATH)
    assert response.status_code == 200 and response.json() == UNAVAILABLE
    assert len(requests) == 1


async def _redirect(request: web.Request) -> web.StreamResponse:
    raise web.HTTPFound("/elsewhere")


async def _oversized(request: web.Request) -> web.StreamResponse:
    return web.Response(text=json.dumps(_payload()) + " " * compute_companion._MAX_BODY_BYTES)


async def _error(request: web.Request) -> web.StreamResponse:
    return web.Response(status=500, text="private-error")


async def _not_json(request: web.Request) -> web.StreamResponse:
    return web.Response(text="private-error")


async def _slow(request: web.Request) -> web.StreamResponse:
    await asyncio.sleep(2)
    return web.json_response(_payload())


@pytest.mark.parametrize("respond", [_redirect, _oversized, _error, _not_json, _slow])
async def test_failed_requests_are_unavailable_and_private(
    async_client, db_setup, configure, monkeypatch, caplog, respond
):
    monkeypatch.setattr(compute_companion, "_TIMEOUT_SECONDS", 0.2 if respond is _slow else 3)
    with caplog.at_level(logging.DEBUG):
        async with _companion(configure, respond) as requests:
            url = get_settings().compute_companion_url
            response = await async_client.get(PATH)
    assert response.status_code == 200 and response.json() == UNAVAILABLE
    assert [request.path for request in requests] == ["/v1/status"]
    records = [record for record in caplog.records if record.name == compute_companion.__name__]
    assert len(records) == 1
    assert url is not None
    logged = "\n".join(record.getMessage() for record in caplog.records if record.name.startswith("app."))
    for private in (TOKEN, url, "private-error"):
        assert private not in logged


async def test_rejected_token_is_unavailable(async_client, db_setup, configure):
    async with _companion(configure, _json(_payload())) as requests:
        configure(get_settings().compute_companion_url, "wrong-token")
        assert (await async_client.get(PATH)).json() == UNAVAILABLE
        assert len(requests) == 1


async def test_missing_token_sends_no_request(async_client, db_setup, configure):
    async with _companion(configure, _json(_payload())) as requests:
        configure(get_settings().compute_companion_url, None)
        assert (await async_client.get(PATH)).json() == UNAVAILABLE
        assert requests == []


@pytest.mark.parametrize(
    "url",
    [
        "http://compute.example.com",
        "http://10.0.0.1:8080",
        "http://localhost.example.com",
        "ftp://compute.example.com",
        "https://user:password@compute.example.com",
        "https://compute.example.com?key=value",
        "https://compute.example.com#fragment",
        "https://[broken",
        "compute.example.com",
    ],
)
def test_unsafe_urls_are_refused(url):
    with pytest.raises(ValueError):
        compute_companion._status_url(url)


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://compute.example.com/", "https://compute.example.com/v1/status"),
        ("https://compute.example.com/base", "https://compute.example.com/base/v1/status"),
        ("http://localhost:8080", "http://localhost:8080/v1/status"),
        ("http://[::1]:8080", "http://[::1]:8080/v1/status"),
    ],
)
def test_supported_urls(url, expected):
    assert compute_companion._status_url(url) == expected


async def test_companion_request_leaves_the_database_session_unused(app_instance, async_client, db_setup, configure):
    session = MagicMock()
    context = DashboardContext(session=session, repository=MagicMock(), service=MagicMock())
    app_instance.dependency_overrides[get_dashboard_context] = lambda: context
    async with _companion(configure, _json(_payload())):
        assert (await async_client.get(PATH)).json()["status"] == "current"
    assert session.mock_calls == []


async def test_companion_requires_account_administration(app_instance, async_client, db_setup, configure, monkeypatch):
    from tests.integration.test_dashboard_permission_gates import _principal_without, _use_principal

    _use_principal(app_instance, monkeypatch, _principal_without(Permission.ACCOUNTS_WRITE))
    async with _companion(configure, _json(_payload())) as requests:
        assert (await async_client.get(PATH)).status_code == 403
        assert requests == []


async def test_enrollment_is_unavailable_with_a_companion(app_instance, async_client, configure, monkeypatch):
    monkeypatch.setattr(
        cloud_enrollment.asyncio, "open_unix_connection", MagicMock(side_effect=AssertionError("dispatcher contacted"))
    )
    actor = admin_principal(auth_mode=DashboardAuthMode.TRUSTED_HEADER, actor="test-manager")
    gate = require_dashboard_permission(Permission.ACCOUNTS_WRITE)
    monkeypatch.setitem(app_instance.dependency_overrides, gate, lambda: actor)
    configure("https://compute.example.com")
    body = {"action": "connect", "alias": "builder", "workspace": "team"}
    response = await async_client.post(f"{PATH}/enrollment", json=body)
    assert response.json() == {"state": "unavailable"}


@pytest.mark.parametrize("change", [{"workspace": None}, {"plan": None}, {"slots": 0}, {"revision": None}])
async def test_database_source_still_requires_complete_rows(change):
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from app.modules.dashboard.cloud_compute import read_cloud_status

    now = datetime.now(UTC)
    seat = dict(alias="build", workspace="team", plan="team", slots=1, busy=0, state="ready", workloads=[])
    job = dict(
        id="run-1",
        workload="ci",
        revision="a" * 40,
        seat="build",
        state="running",
        thread=None,
        created=now,
        started=now,
        finished=None,
        receipt=None,
    )
    session = MagicMock()
    session.get_bind.return_value.dialect.name = "postgresql"
    session.scalar = AsyncMock(return_value=True)
    row = SimpleNamespace(checked=now, accounts=[seat], jobs=[job])
    session.execute = AsyncMock(return_value=MagicMock(one_or_none=lambda: row))
    assert (await read_cloud_status(session)).status == "current"
    (job if "revision" in change else seat).update(change)
    assert (await read_cloud_status(session)).status == "unavailable"
