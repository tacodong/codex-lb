"""Optional admission policy for public, authenticated HTTP text generation."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import Request
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

from app.core.exceptions import ProxyModelNotAllowed
from app.modules.api_keys.service import ApiKeyData

Operation = Literal["responses", "chat"]
HttpExceptions = dict[str, frozenset[Operation]]
_ROUTES: dict[str, Operation] = {
    "/v1/responses": "responses",
    "/backend-api/codex/responses": "responses",
    "/v1/chat/completions": "chat",
}


class _ExceptionRule(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    key_id: UUID
    routes: frozenset[Operation] = Field(min_length=1)
    reason: str = Field(min_length=1)


def load_http_exceptions() -> HttpExceptions | None:
    path = os.getenv("CODEX_LB_HTTP_INFERENCE_EXCEPTIONS_FILE")
    if path is None:
        return None
    rules = TypeAdapter(list[_ExceptionRule]).validate_json(Path(path).read_bytes())
    result = {str(row.key_id): row.routes for row in rules}
    if len(result) != len(rules):
        raise ValueError("Duplicate HTTP exception")
    return result


def check_http_inference(request: Request, key: ApiKeyData | None) -> None:
    if key is None or request.method != "POST":
        return
    # FastAPI has already resolved trailing slashes and the Codex v1 alias.
    operation = _ROUTES.get(request.scope["route"].path.rstrip("/"))
    allowed: HttpExceptions | None = request.app.state.http_inference_exceptions
    if operation and allowed is not None and operation not in allowed.get(key.id, ()):
        raise ProxyModelNotAllowed(
            "Use a persistent Responses WebSocket for text generation with this API key.",
            code="websocket_required",
        )
