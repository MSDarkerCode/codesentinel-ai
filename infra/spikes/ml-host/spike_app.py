"""T-INF-005 hosting spike: the real ML skeleton (apps/ml) plus a dummy ~150 MB ONNX model.

SPIKE ONLY. Never deploy this image beyond a measurement run: the probes below are not part of
the ML service contract.

Probes, registered only when SPIKE_PROBES=1. They return timings and memory figures only: no
request data, no environment values, no secrets. When SPIKE_TOKEN is set, every probe requires
the header `X-Spike-Token: <token>`; use a token for any run on a public host.
  GET  /spike/ready  200 once the model is loaded in this worker (with its pid), else 503
  GET  /spike/stats  process and container memory, OOM counters, CPU limit, timings
  POST /spike/infer  one inference on a fixed input; at most one at a time per worker (else 429)
The real /healthz, /readyz and JWT-protected /v1/* routes are unchanged.

Environment (spike-only names, not in any service's .env.example):
  ML_SERVICE_JWT_KEY  required by apps/ml (≥ 32 characters); use a throwaway value
  SPIKE_PROBES        "1" to register the probes (default off)
  SPIKE_TOKEN         optional shared token for the probes
  SPIKE_MODEL_PATH    model file (default /srv/model/dummy.onnx)
  SPIKE_ORT_THREADS   ONNX Runtime intra-op threads (default 1)

Run: uvicorn spike_app:app
"""

import asyncio
import hmac
import os
import time
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import numpy as np
import onnxruntime as ort
from app.main import create_app
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from fastapi.responses import JSONResponse


def _process_started() -> float:
    """Wall-clock start of this process (Linux /proc), so timings include interpreter startup."""
    try:
        start_ticks = int(Path("/proc/self/stat").read_text().rsplit(")", 1)[1].split()[19])
        boot_time = next(
            int(line.split()[1])
            for line in Path("/proc/stat").read_text().splitlines()
            if line.startswith("btime ")
        )
    except (OSError, ValueError, IndexError, StopIteration):
        return time.time()
    return boot_time + start_ticks / os.sysconf("SC_CLK_TCK")


IMPORT_STARTED = _process_started()

MODEL_PATH = Path(os.environ.get("SPIKE_MODEL_PATH", "/srv/model/dummy.onnx"))
ORT_THREADS = int(os.environ.get("SPIKE_ORT_THREADS", "1"))
PROBES_ENABLED = os.environ.get("SPIKE_PROBES") == "1"
PROBE_TOKEN = os.environ.get("SPIKE_TOKEN", "")
CGROUP = Path("/sys/fs/cgroup")


class _Model:
    session: ort.InferenceSession | None = None
    load_started: float | None = None
    load_seconds: float | None = None
    ready_at: float | None = None
    error: str | None = None


MODEL = _Model()
IMPORT_SECONDS = time.time() - IMPORT_STARTED
_INFER_SLOT = asyncio.Semaphore(1)


def _load() -> None:
    MODEL.load_started = time.time()
    try:
        options = ort.SessionOptions()
        options.intra_op_num_threads = ORT_THREADS
        options.inter_op_num_threads = 1
        session = ort.InferenceSession(str(MODEL_PATH), options, providers=["CPUExecutionProvider"])
        session.run(None, {"input": np.ones((1, 768), dtype=np.float32)})  # warm-up
    except Exception as exc:  # spike: report any load failure instead of crashing
        MODEL.error = type(exc).__name__
        return
    MODEL.session = session
    MODEL.ready_at = time.time()
    MODEL.load_seconds = MODEL.ready_at - MODEL.load_started


def _read_int(path: Path) -> int | None:
    try:
        raw = path.read_text().strip()
    except OSError:
        return None
    return None if raw in ("max", "") else int(raw.split()[0])


def _read_keyed(path: Path, keys: tuple[str, ...]) -> dict[str, int] | None:
    """`key value` lines (cgroup v2 memory.events), limited to `keys`."""
    try:
        lines = path.read_text().splitlines()
    except OSError:
        return None
    values = dict(line.split() for line in lines if len(line.split()) == 2)
    return {key: int(values[key]) for key in keys if key in values}


def _proc_status_kb(field: str) -> int | None:
    try:
        lines = Path("/proc/self/status").read_text().splitlines()
    except OSError:
        return None
    for line in lines:
        if line.startswith(f"{field}:"):
            return int(line.split()[1])
    return None


def _cpu_limit() -> float | None:
    try:
        quota, period = (CGROUP / "cpu.max").read_text().split()
    except (OSError, ValueError):
        return None
    return None if quota == "max" else int(quota) / int(period)


def _stats() -> dict[str, Any]:
    now = time.time()
    return {
        "pid": os.getpid(),
        "uptime_s": round(now - IMPORT_STARTED, 3),
        "import_s": round(IMPORT_SECONDS, 3),
        "model_load_s": None if MODEL.load_seconds is None else round(MODEL.load_seconds, 3),
        "ready_after_import_s": None
        if MODEL.ready_at is None
        else round(MODEL.ready_at - IMPORT_STARTED, 3),
        "model_error": MODEL.error,
        "model_bytes": MODEL_PATH.stat().st_size if MODEL_PATH.exists() else None,
        "process_rss_kb": _proc_status_kb("VmRSS"),
        "process_peak_rss_kb": _proc_status_kb("VmHWM"),
        "cgroup_memory_current": _read_int(CGROUP / "memory.current"),
        "cgroup_memory_peak": _read_int(CGROUP / "memory.peak"),
        "cgroup_memory_max": _read_int(CGROUP / "memory.max"),
        # oom_kill > 0 means the kernel killed a process in this container (cgroup v2).
        "cgroup_memory_events": _read_keyed(CGROUP / "memory.events", ("oom", "oom_kill")),
        "cgroup_cpu_limit": _cpu_limit(),
        "cpu_count": os.cpu_count(),
        "ort_threads": ORT_THREADS,
    }


async def _require_token(x_spike_token: str = Header(default="")) -> None:
    if PROBE_TOKEN and not hmac.compare_digest(x_spike_token.encode(), PROBE_TOKEN.encode()):
        raise HTTPException(status_code=404)


router = APIRouter(prefix="/spike", tags=["spike"], dependencies=[Depends(_require_token)])


@router.get("/ready")
async def ready() -> JSONResponse:
    ok = MODEL.session is not None
    return JSONResponse(
        {"ready": ok, "pid": os.getpid(), "error": MODEL.error},
        status_code=200 if ok else 503,
    )


@router.get("/stats")
async def stats() -> dict[str, Any]:
    return _stats()


@router.post("/infer")
async def infer() -> JSONResponse:
    session = MODEL.session
    if session is None:
        return JSONResponse({"ready": False}, status_code=503)
    if _INFER_SLOT.locked():
        return JSONResponse({"busy": True}, status_code=429)
    async with _INFER_SLOT:
        started = time.perf_counter()
        (output,) = await asyncio.to_thread(
            session.run, None, {"input": np.ones((1, 768), dtype=np.float32)}
        )
    return JSONResponse(
        {
            "infer_ms": round((time.perf_counter() - started) * 1000, 2),
            "outputs": output.shape[1],
        }
    )


app = create_app()
_inner_lifespan = app.router.lifespan_context


@asynccontextmanager
async def _lifespan(application: FastAPI) -> AsyncIterator[None]:
    async with _inner_lifespan(application):
        # Load in a thread so /healthz answers while the model loads (liveness before readiness).
        task = asyncio.create_task(asyncio.to_thread(_load))
        yield
        await task


app.router.lifespan_context = _lifespan
if PROBES_ENABLED:
    app.include_router(router)
