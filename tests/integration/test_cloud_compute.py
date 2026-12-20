import pytest

pytestmark = pytest.mark.integration


async def test_cloud_compute_disabled_without_schema(async_client, db_setup):
    response = await async_client.get("/api/dashboard/cloud-compute")
    assert response.status_code == 200
    assert response.json() == {"status": "disabled", "checked": None, "accounts": [], "jobs": []}
