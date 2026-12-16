# Code Execution Sandbox

| Field | Value |
|---|---|
| Document ID | SEC-03 |
| Version | 1.0 (Draft) |
| Owner | DA-SEC · DA-ML |
| Date | 2026-12-16 |
| Related | [UNTRUSTED_CODE_HANDLING](UNTRUSTED_CODE_HANDLING.md) · [SECURITY §4.5](../architecture/SECURITY.md) · [STATIC_ANALYSIS_DESIGN](../analysis/STATIC_ANALYSIS_DESIGN.md) · [DOCKER_ARCHITECTURE](../operations/DOCKER_ARCHITECTURE.md) · NFR-SEC-06 · T19 |

## 1. Decision: Code Execution Is Not Supported

CodeSentinel AI performs **static analysis only**. User code is never run, compiled, built, tested, imported or evaluated, in any environment, by any feature (NFR-SEC-06). This includes:

| Not supported | Instead |
|---|---|
| Running user code or tests to confirm a bug | Static rules + ML probability |
| Compiling C/C++ to check fixes | AI fix suggestions are verified statically by `/v1/verify-patch` (re-parse + re-analyze, [TOOL_DEFINITIONS](../ai/TOOL_DEFINITIONS.md)) |
| Installing a repo's dependencies | Repo scans read files via the GitHub API only |
| Dynamic analysis / fuzzing | Out of scope ([SCOPE](../requirements/SCOPE.md)) |

Adding any execution capability requires a new ADR, a THREAT_MODEL update and owner approval; it would need a separate isolated runtime (e.g. gVisor/Firecracker microVM, no network, no secrets), not the ML container.

## 2. What Does Run: Analyzer Subprocesses

The only programs that touch user code outside the ML Python process are Semgrep and Bandit in the async deep tier ([STATIC_ANALYSIS_DESIGN](../analysis/STATIC_ANALYSIS_DESIGN.md)). They read code as data. The sandbox below limits damage if an analyzer has a parsing vulnerability (T19).

| Control | Setting | Enforced by |
|---|---|---|
| SB-1 Fixed binary and args | Absolute path to pinned binary; argument list built in code; config from the image only (`--config /srv/rules/…`); `--metrics=off`, `--disable-version-check` | `app/analyzers/runner.py` |
| SB-2 No shell | `subprocess.run([...], shell=False)`; no user string in argv except generated temp file paths | Code review + Bandit rule B602/B603 |
| SB-3 Generated file names | Code written to `/tmp/cs-<uuid>/u<n>.<ext>`; original names never used | Runner |
| SB-4 Time limit | `timeout=10` s per batch; kill process group on timeout | Runner |
| SB-5 Resource limits | `resource.setrlimit` in `preexec_fn`: CPU 15 s, address space 1 GB, open files 256, no core dumps, `RLIMIT_NPROC` 64 | Runner |
| SB-6 Environment | Empty env except `PATH`, `HOME=/tmp/cs-<uuid>`, `LANG`; no service secrets passed | Runner |
| SB-7 Filesystem | Container root read-only; `/tmp` tmpfs; temp dir deleted in `finally` | Image + host config |
| SB-8 Network | Container egress denied where the host supports it; analyzers configured offline | Host network policy |
| SB-9 User | Non-root UID 10001; no capabilities (`--cap-drop=ALL`), `no-new-privileges` | Image + host config |
| SB-10 Output limits | Read at most 5 MB of stdout; parse JSON with size cap; ignore stderr beyond 64 KB | Runner |
| SB-11 Isolation from serving | Deep-tier analyzers run in the worker-only ML deployment profile (`ML_ANALYZERS=on`), not in the synchronous request path | Config |

tree-sitter parsing is in-process (a library, not execution of user code), bounded by input caps and the 2 s parse timeout.

## 3. Runner Sketch

```python
# apps/ml/app/analyzers/runner.py (sketch)
def run_analyzer(binary: str, args: list[str], files: dict[str, str]) -> bytes:
    workdir = Path(tempfile.mkdtemp(prefix="cs-", dir="/tmp"))
    try:
        paths = []
        for i, (lang_ext, code) in enumerate(files.items()):
            p = workdir / f"u{i}.{lang_ext}"
            p.write_text(code, encoding="utf-8")
            paths.append(str(p))
        proc = subprocess.run(
            [binary, *args, *paths], shell=False, cwd=workdir, env=SAFE_ENV(workdir),
            capture_output=True, timeout=10, preexec_fn=apply_limits, start_new_session=True,
        )
        return proc.stdout[:5 * 1024 * 1024]
    except subprocess.TimeoutExpired:
        raise AnalyzerTimeout()
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
```

## 4. Tests

| ID | Test |
|---|---|
| SBT-1 | File named `$(touch /tmp/pwned).c` → analyzer receives `u0.c`; `/tmp/pwned` absent |
| SBT-2 | Analyzer replaced in test with a script that sleeps 60 s → killed at 10 s; process group gone |
| SBT-3 | Test binary allocating 2 GB → killed by rlimit; service healthy |
| SBT-4 | Test binary attempting outbound connection → fails (staging network policy check) |
| SBT-5 | `env` inside test binary shows no secrets |
| SBT-6 | Temp dirs cleaned after success, failure and timeout |

Command: `cd apps/ml && uv run pytest tests/security/test_sandbox.py`
