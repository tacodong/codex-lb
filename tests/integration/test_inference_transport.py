from __future__ import annotations

import json
from uuid import uuid4

import pytest

from app.core.auth.inference_transport import load_http_exceptions

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    "path",
    [
        "/v1/responses",
        "/v1/responses/",
        "/backend-api/codex/responses",
        "/backend-api/codex/v1/responses/",
        "/v1/chat/completions",
        "/v1/chat/completions/",
    ],
)
async def test_keyed_http_generation_rejected_after_auth(async_client, app_instance, path, monkeypatch):
    key = (await async_client.post("/api/api-keys/", json={"name": "socket"})).json()
    monkeypatch.setattr(app_instance.state, "proxy_api_keys_required", True)
    monkeypatch.setattr(app_instance.state, "http_inference_exceptions", {})
    headers = {"authorization": "Bearer " + key["key"]}
    assert (await async_client.post(path, json={})).status_code == 401
    denied = await async_client.post(path, json={}, headers=headers)
    assert denied.status_code == 403
    assert denied.json()["error"]["code"] == "websocket_required"
    assert (await async_client.get("/v1/models", headers=headers)).status_code == 200
    assert (await async_client.post("/v1/responses/compact", json={}, headers=headers)).status_code != 403
    monkeypatch.setattr(app_instance.state, "http_inference_exceptions", {key["id"]: {"responses"}})
    result = await async_client.post(path, json={}, headers=headers)
    assert result.status_code == (403 if "/chat/" in path else 400)
    monkeypatch.setattr(app_instance.state, "http_inference_exceptions", None)
    assert (await async_client.post(path, json={}, headers=headers)).status_code != 403


def test_exception_file_is_explicit_and_fails_closed(tmp_path, monkeypatch):
    var = "CODEX_LB_HTTP_INFERENCE_EXCEPTIONS_FILE"
    monkeypatch.delenv(var, raising=False)
    assert load_http_exceptions() is None
    path = tmp_path / "policy.json"
    monkeypatch.setenv(var, str(path))
    with pytest.raises(FileNotFoundError):
        load_http_exceptions()
    row = {"key_id": str(uuid4()), "routes": ["chat"], "reason": "HTTP adapter"}
    for invalid in [{}, [row, row], [dict(row, routes=["*"])], [dict(row, key_id="*")], [dict(row, reason="")]]:
        path.write_text(json.dumps(invalid))
        with pytest.raises(ValueError):
            load_http_exceptions()
    path.write_text(json.dumps([row]))
    assert load_http_exceptions() == {row["key_id"]: frozenset({"chat"})}
