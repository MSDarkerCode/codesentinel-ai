"""AC-F11-2 (ML part): request IDs are accepted or generated, echoed, and present in the logs."""

import re

import pytest
from fastapi.testclient import TestClient

from tests.conftest import LogCapture

GENERATED = re.compile(r"^req_[0-9a-f]{24}$")


def test_ac_f11_2_valid_incoming_request_id_is_echoed_and_logged(
    client: TestClient, logs: LogCapture
) -> None:
    response = client.get("/healthz", headers={"X-Request-Id": "req_01JF5W3Q8M2Z"})
    assert response.headers["X-Request-Id"] == "req_01JF5W3Q8M2Z"
    [line] = logs.events("request_completed")
    assert line["requestId"] == "req_01JF5W3Q8M2Z"
    assert line["http"]["method"] == "GET"
    assert line["http"]["route"] == "/healthz"
    assert line["http"]["status"] == 200
    assert isinstance(line["http"]["durationMs"], float)
    assert {"ts", "level", "service", "env", "version"} <= line.keys()
    assert line["service"] == "ml"


@pytest.mark.parametrize("incoming", [None, "", "has spaces", "x" * 65, "semi;colon"])
def test_ac_f11_2_missing_or_invalid_request_id_is_replaced(
    client: TestClient, incoming: str | None
) -> None:
    headers = {} if incoming is None else {"X-Request-Id": incoming}
    generated = client.get("/healthz", headers=headers).headers["X-Request-Id"]
    assert GENERATED.fullmatch(generated)


def test_generated_request_ids_are_unique(client: TestClient) -> None:
    ids = {client.get("/healthz").headers["X-Request-Id"] for _ in range(20)}
    assert len(ids) == 20


def test_error_responses_carry_the_same_request_id_in_body_header_and_log(
    client: TestClient, logs: LogCapture
) -> None:
    response = client.get("/v1/models", headers={"X-Request-Id": "trace-me-1"})
    assert response.json()["error"]["request_id"] == "trace-me-1"
    assert response.headers["X-Request-Id"] == "trace-me-1"
    [line] = logs.events("request_failed")
    assert line["requestId"] == "trace-me-1"
    assert line["code"] == "UNAUTHENTICATED"
    assert line["level"] == "warn"
    assert line["http"]["route"] == "/v1/models"


def test_readiness_probe_503_is_logged_as_completed_not_failed(
    client: TestClient, logs: LogCapture
) -> None:
    client.get("/readyz")
    [line] = logs.events("request_completed")
    assert line["level"] == "info"
    assert line["http"]["status"] == 503
    assert "code" not in line
    assert not logs.events("request_failed")
