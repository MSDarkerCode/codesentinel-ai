"""Measure a running spike container (T-INF-005). Standard library only; Python 3.13.

  python measure.py boot --url URL --label NAME [--workers N]
      poll /spike/ready until N distinct workers answered 200: time to ready
  python measure.py wake --url URL --label NAME
      first request after idle: wake time, plus whether the process had restarted
  python measure.py warm --url URL --label NAME [-n 50]
      inference latency (client and server) and memory before/after

The container must run with SPIKE_PROBES=1. If it has SPIKE_TOKEN set, export the same value as
SPIKE_TOKEN here; it is sent as a header and never printed.

Prints one JSON object. The URL and token are not included, and only allow-listed numeric stats
are copied from the host, so results can be committed. Waits use deadlines and short polls.
Percentiles are nearest-rank on the sorted samples (index round(q*(n-1)), Python's round).
"""

import argparse
import json
import os
import statistics
import sys
import time
from http.client import HTTPConnection, HTTPException, HTTPSConnection
from typing import Any
from urllib.parse import SplitResult, urlsplit

POLL_S = 0.5
MAX_BODY = 65_536
STATS_KEYS = (
    "pid",
    "uptime_s",
    "import_s",
    "model_load_s",
    "ready_after_import_s",
    "model_error",
    "model_bytes",
    "process_rss_kb",
    "process_peak_rss_kb",
    "cgroup_memory_current",
    "cgroup_memory_peak",
    "cgroup_memory_max",
    "cgroup_memory_events",
    "cgroup_cpu_limit",
    "cpu_count",
    "ort_threads",
)


def _parse_base(url: str) -> SplitResult:
    parts = urlsplit(url.rstrip("/"))
    if parts.scheme not in ("http", "https") or not parts.hostname:
        sys.exit("--url must be an http(s) URL with a host")
    try:
        _ = parts.port
    except ValueError:
        sys.exit("--url has an invalid port")
    return parts


class Client:
    def __init__(self, base: SplitResult) -> None:
        self.base = base
        token = os.environ.get("SPIKE_TOKEN", "")
        self.headers = {"X-Spike-Token": token} if token else {}

    def request(
        self, path: str, method: str = "GET", timeout: float = 30.0
    ) -> tuple[int, dict[str, Any]]:
        """Status and JSON body; status 0 when the host did not answer (refused, reset, timeout)."""
        connection_class = HTTPSConnection if self.base.scheme == "https" else HTTPConnection
        conn = connection_class(self.base.hostname or "", self.base.port, timeout=timeout)
        try:
            conn.request(
                method,
                self.base.path + path,
                body=b"" if method == "POST" else None,
                headers=self.headers,
            )
            resp = conn.getresponse()
            raw = resp.read(MAX_BODY)
            try:
                body = json.loads(raw or b"{}")
            except json.JSONDecodeError:
                body = {}
            return resp.status, body if isinstance(body, dict) else {}
        except (OSError, HTTPException):
            return 0, {}
        finally:
            conn.close()

    def stats(self) -> dict[str, Any]:
        _, body = self.request("/spike/stats")
        return {key: body[key] for key in STATS_KEYS if key in body}


def _until_ready(
    client: Client, deadline_s: float, per_request_timeout: float, workers: int
) -> dict[str, Any]:
    started = time.monotonic()
    first_answer: float | None = None
    first_ready: float | None = None
    ready_pids: set[int] = set()
    attempts = 0
    while (elapsed := time.monotonic() - started) < deadline_s:
        attempts += 1
        status, body = client.request("/spike/ready", timeout=per_request_timeout)
        now = time.monotonic() - started
        if status and first_answer is None:
            first_answer = now
        if status == 200:
            first_ready = first_ready if first_ready is not None else now
            if isinstance(body.get("pid"), int):
                ready_pids.add(body["pid"])
            if len(ready_pids) >= workers or workers <= 1:
                return {
                    "ready": True,
                    "time_to_ready_s": round(now, 3),
                    "time_to_first_worker_ready_s": round(first_ready, 3),
                    "time_to_first_http_answer_s": round(first_answer or 0.0, 3),
                    "workers_seen_ready": len(ready_pids),
                    "attempts": attempts,
                }
            time.sleep(POLL_S / 10)  # short poll: another worker may answer the next request
            continue
        time.sleep(POLL_S)
    return {
        "ready": False,
        "gave_up_after_s": round(elapsed, 3),
        "workers_seen_ready": len(ready_pids),
        "attempts": attempts,
    }


def boot(client: Client, deadline_s: float, workers: int) -> dict[str, Any]:
    result = _until_ready(client, deadline_s, per_request_timeout=10.0, workers=workers)
    if result["ready"]:
        result["stats"] = client.stats()
    return result


def wake(client: Client, deadline_s: float) -> dict[str, Any]:
    # One long request first: a sleeping host holds it while the container starts.
    result = _until_ready(client, deadline_s, per_request_timeout=deadline_s, workers=1)
    if result["ready"]:
        stats = client.stats()
        result["stats"] = stats
        # A small uptime means the process (re)started. That is consistent with sleep, but a
        # crash, an OOM kill or a redeploy look the same; check memory events and deploy logs.
        result["process_restarted"] = stats.get("uptime_s", 1e9) < result["time_to_ready_s"] + 60
    return result


def _pct(values: list[float], q: float) -> float:
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, round(q * (len(ordered) - 1))))
    return round(ordered[index], 2)


def warm(client: Client, n: int) -> dict[str, Any]:
    before = client.stats()
    client_ms: list[float] = []
    server_ms: list[float] = []
    failures = 0
    for _ in range(n):
        started = time.perf_counter()
        status, body = client.request("/spike/infer", method="POST")
        elapsed = (time.perf_counter() - started) * 1000
        infer_ms = body.get("infer_ms")
        if status == 200 and isinstance(infer_ms, int | float):
            client_ms.append(elapsed)
            server_ms.append(float(infer_ms))
        else:
            failures += 1
    after = client.stats()
    summary: dict[str, Any] = {"requests": n, "failures": failures}
    if client_ms:
        summary |= {
            "client_ms_p50": _pct(client_ms, 0.50),
            "client_ms_p95": _pct(client_ms, 0.95),
            "server_infer_ms_p50": _pct(server_ms, 0.50),
            "server_infer_ms_p95": _pct(server_ms, 0.95),
            "client_ms_mean": round(statistics.fmean(client_ms), 2),
            "client_ms_raw": [round(v, 2) for v in client_ms],
            "server_infer_ms_raw": [round(v, 2) for v in server_ms],
        }
    return summary | {"stats_before": before, "stats_after": after}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["boot", "wake", "warm"])
    parser.add_argument("--url", required=True)
    parser.add_argument("--label", required=True)
    parser.add_argument("--deadline", type=float, default=600.0)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("-n", type=int, default=50)
    args = parser.parse_args()
    client = Client(_parse_base(args.url))
    measured_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    if args.mode == "boot":
        data = boot(client, args.deadline, args.workers)
    elif args.mode == "wake":
        data = wake(client, args.deadline)
    else:
        data = warm(client, args.n)
    print(json.dumps({"label": args.label, "mode": args.mode, "measured_at": measured_at} | data))


if __name__ == "__main__":
    main()
