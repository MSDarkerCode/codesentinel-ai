"""UCH-3, MA-5, LOGGING_MONITORING §3.4: code and tokens never reach a log line."""

import structlog
from fastapi.testclient import TestClient

from app.core.logging import REDACTED
from app.core.security import mint_service_token
from tests.conftest import FAKE_KEY, LogCapture

CODE_MARKER = "int leak_marker_fn(char *s) { char b[8]; strcpy(b, s); }"
QUERY_MARKER = "query-marker-value"


def test_request_with_code_and_token_logs_neither(client: TestClient, logs: LogCapture) -> None:
    token = mint_service_token(FAKE_KEY)
    for path in ("/v1/models", "/v1/analyze", "/unknown"):
        client.post(
            f"{path}?st={QUERY_MARKER}",
            json={"code": CODE_MARKER, "language": "c"},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert logs.records(), "expected request log lines"
    for marker in (token, CODE_MARKER, "leak_marker_fn", QUERY_MARKER, FAKE_KEY):
        assert marker not in logs.text


def test_unmatched_routes_are_logged_without_their_raw_path(
    client: TestClient, logs: LogCapture
) -> None:
    client.get("/v1/leak-marker-path")
    assert "leak-marker-path" not in logs.text
    assert logs.events("request_failed")[0]["http"]["route"] == "unmatched"


def test_redaction_processor_masks_sensitive_keys_at_any_depth(logs: LogCapture) -> None:
    structlog.get_logger().info(
        "probe",
        code=CODE_MARKER,
        nested={"Authorization": "Bearer x", "items": [{"snippet": CODE_MARKER}]},
        units=3,
    )
    [line] = logs.events("probe")
    assert line["code"] == REDACTED
    assert line["nested"]["Authorization"] == REDACTED
    assert line["nested"]["items"][0]["snippet"] == REDACTED
    assert line["units"] == 3
    assert CODE_MARKER not in logs.text


def test_error_codes_survive_redaction_but_other_code_values_do_not(logs: LogCapture) -> None:
    log = structlog.get_logger()
    log.info("probe_error", code="UNAUTHENTICATED")
    log.info("probe_other", code="UNAUTHENTICATED_BUT_NOT_A_CATALOGUE_CODE")
    assert logs.events("probe_error")[0]["code"] == "UNAUTHENTICATED"
    assert logs.events("probe_other")[0]["code"] == REDACTED
