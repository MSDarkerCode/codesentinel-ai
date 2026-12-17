"""Measure a running spike container (T-INF-005). Standard library only; Python 3.13.

  python measure.py boot --url URL --label NAME   poll /spike/ready until 200: time to ready
  python measure.py wake --url URL --label NAME   first request after idle: wake time + uptime
  python measure.py warm --url URL --label NAME [-n 50]   inference latency and memory

Prints one JSON object. The URL is not included in the output, so results can be committed.
Waits use deadlines and short polls, never fixed sleeps on the result path.
"""

import argparse
import json
import statistics
import sys
import time
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from typing import Any
from urllib.parse import urlsplit

POLL_S = 0.5


def _request(url: str, method: str = "GET", timeout: float = 30.0) -> tuple[int, dict[str, Any]]:
    """Status and JSON body; status 0 when the host did not answer (refused, reset, timeout)."""
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        raise ValueError("only http(s) URLs are measured")
    connection_class = HTTPSConnection if parts.scheme == "https" else HTTPConnection
    conn = connection_class(parts.hostname, parts.port, timeout=timeout)
    try:
        conn.request(
            method,
            (parts.path or "/") + (f"?{parts.query}" if parts.query else ""),
            body=b"" if method == "POST" else None,
        )
        resp = conn.getresponse()
        raw = resp.read()
        try:
            body = json.loads(raw or b"{}")
        except json.JSONDecodeError:
            body = {}
        return resp.status, body if isinstance(body, dict) else {}
    except (OSError, HTTPException):
        return 0, {}
    finally:
        conn.close()


def _until_ready(base: str, deadline_s: float, per_request_timeout: float) -> dict[str, Any]:
    started = time.monotonic()
    first_answer: float | None = None
    attempts = 0
    while (elapsed := time.monotonic() - started) < deadline_s:
        attempts += 1
        status, _ = _request(f"{base}/spike/ready", timeout=per_request_timeout)
        if status and first_answer is None:
            first_answer = time.monotonic() - started
        if status == 200:
            return {
                "ready": True,
                "time_to_ready_s": round(time.monotonic() - started, 3),
                "time_to_first_http_answer_s": round(first_answer or 0.0, 3),
                "attempts": attempts,
            }
        time.sleep(POLL_S)
    return {"ready": False, "gave_up_after_s": round(elapsed, 3), "attempts": attempts}


def boot(base: str, deadline_s: float) -> dict[str, Any]:
    result = _until_ready(base, deadline_s, per_request_timeout=10.0)
    if result["ready"]:
        result["stats"] = _request(f"{base}/spike/stats")[1]
    return result


def wake(base: str, deadline_s: float) -> dict[str, Any]:
    # One long request first: a sleeping host holds it while the container starts.
    result = _until_ready(base, deadline_s, per_request_timeout=deadline_s)
    if result["ready"]:
        stats = _request(f"{base}/spike/stats")[1]
        result["stats"] = stats
        # A small uptime proves the process was (re)started, i.e. the service had slept.
        result["process_restarted"] = stats.get("uptime_s", 1e9) < result["time_to_ready_s"] + 60
    return result


def _pct(values: list[float], q: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(q * (len(ordered) - 1))))
    return round(ordered[index], 2)


def warm(base: str, n: int) -> dict[str, Any]:
    before = _request(f"{base}/spike/stats")[1]
    client_ms: list[float] = []
    server_ms: list[float] = []
    failures = 0
    for _ in range(n):
        started = time.perf_counter()
        status, body = _request(f"{base}/spike/infer", method="POST")
        elapsed = (time.perf_counter() - started) * 1000
        if status == 200:
            client_ms.append(elapsed)
            server_ms.append(float(body["infer_ms"]))
        else:
            failures += 1
    after = _request(f"{base}/spike/stats")[1]
    summary: dict[str, Any] = {"requests": n, "failures": failures}
    if client_ms:
        summary |= {
            "client_ms_p50": _pct(client_ms, 0.50),
            "client_ms_p95": _pct(client_ms, 0.95),
            "server_infer_ms_p50": _pct(server_ms, 0.50),
            "server_infer_ms_p95": _pct(server_ms, 0.95),
            "client_ms_mean": round(statistics.fmean(client_ms), 2),
        }
    return summary | {"stats_before": before, "stats_after": after}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["boot", "wake", "warm"])
    parser.add_argument("--url", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--deadline", type=float, default=600.0)
    parser.add_argument("-n", type=int, default=50)
    args = parser.parse_args()
    base = args.url.rstrip("/")
    if not base.startswith(("http://", "https://")):
        sys.exit("--url must be http(s)")
    measured_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if args.mode == "boot":
        data = boot(base, args.deadline)
    elif args.mode == "wake":
        data = wake(base, args.deadline)
    else:
        data = warm(base, args.n)
    print(json.dumps({"label": args.label, "mode": args.mode, "measured_at": measured_at} | data))


if __name__ == "__main__":
    main()
