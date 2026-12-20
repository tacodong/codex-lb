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
