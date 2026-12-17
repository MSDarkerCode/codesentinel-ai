"""FR-SYS-01 and the task acceptance "health OK": probes answer without auth."""

from fastapi.testclient import TestClient


def test_fr_sys_01_healthz_is_ok_without_auth(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    assert response.headers["X-Request-Id"]


def test_fr_sys_01_readyz_reports_no_model_set_until_the_registry_exists(
    client: TestClient,
) -> None:
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json() == {"status": "failed", "reason": "no_model_set"}
