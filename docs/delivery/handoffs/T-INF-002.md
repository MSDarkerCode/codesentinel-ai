## Handoff: T-INF-002 Python toolchain for apps/ml and ml-research: uv, ruff, mypy, pytest
- **From:** DA-INFRA (session 2026-12-17) → **To:** DA-ML (T-MLS-001, T-MLD-*), DA-INFRA (T-INF-003, T-INF-004), DA-LEAD (verify.sh proposal)
- **Status:** done (pending owner PR review)
- **Branch / PR:** task/T-INF-002-python-toolchain-for-apps-ml-and-ml-rese

### What was done
- `apps/ml/pyproject.toml`: project `codesentinel-ml`, Python `>=3.13,<3.14`, no runtime dependencies yet; dev group `ruff>=0.17.7,<0.18`, `mypy>=2.5.0,<3`, `pytest>=9.2.0,<10`; `uv_build` backend exposing the `app` package; Ruff (py313, line length 100, rules E W F I B UP SIM RUF S N; `S101` allowed in `tests/**`), mypy `strict` + `warn_unreachable`, pytest `--strict-markers --strict-config -ra`.
- `apps/ml/app/__init__.py`, `apps/ml/app/py.typed` (PEP 561 marker so consumers type-check against `app`), `apps/ml/.python-version` (3.13), `apps/ml/uv.lock`.
- `apps/ml/tests/unit/test_toolchain.py`: Python is 3.13; `app` imports.
- `ml-research/pyproject.toml`: project `codesentinel-ml-research` (not a package), depends on `codesentinel-ml` via `[tool.uv.sources]` editable path `../apps/ml` (ML_ARCHITECTURE AR-1); Ruff `extend`s `apps/ml`'s config; strict mypy; same pytest options. `ml-research/.python-version`, `ml-research/uv.lock`, `ml-research/tests/test_shared_pipeline.py`.

### Evidence
- Acceptance, from fresh virtualenvs (`rm -rf .venv && uv sync`): `apps/ml`: `uv run pytest` → 2 passed, `uv run ruff check .` → All checks passed. `ml-research`: 1 passed, All checks passed. `ruff format --check` and mypy (`app` / `tests`) clean in both.
- `tools/dev/verify.sh e2e`: passed `task-data node:lint node:typecheck node:test ml:ruff ml:mypy ml:unit node:test:int node:test:contract secrets`; skipped `ml:api`, `ml:contract`, `ml:golden` (folders not created yet) and `e2e` (no compose test stack yet). The `ml:*` steps now run instead of being skipped.
- `check_ownership.py --task T-INF-002 --base main`: every `apps/ml/**` and `ml-research/**` file is owned by DA-ML (plus generated delivery docs from the status change). **Owner-approved exception (2026-12-17):** the task card puts the deliverable in these folders; no separate DA-ML review is needed.

### Interfaces produced or changed
- `app` is an installable, typed package; `ml-research` code imports it directly (`import app…`). New pipeline modules belong in `apps/ml/app/pipeline/`, never copied into `ml-research`.
- Commands: `cd apps/ml && uv run ruff check . && uv run ruff format --check . && uv run mypy app && uv run pytest`; same in `ml-research` with `uv run mypy tests` (add more paths as code arrives).

### Decisions made (and why)
- `uv_build` backend with `module-root = ""` so the package stays at `apps/ml/app/` as ML_ARCHITECTURE §4 lays out.
- `ml-research` repeats the `tests/**` `S101` exception: Ruff resolves `per-file-ignores` paths from an `extend`ed file relative to that file (`apps/ml`).
- Version ranges follow DEPENDENCIES ("caret ranges for the baseline major"; `ruff` capped at the 0.17 minor because 0.x minors can change rules); exact versions are in the lockfiles.

### Known issues / limitations
- `tools/dev/verify.sh` checks only `apps/ml`, not `ml-research`. The file is owned by DA-LEAD (no `tools/dev/**` rule in `ownership.yaml`, so the default applies), so it was not changed here.

### Next steps
1. T-MLS-001 (DA-ML): add FastAPI, Pydantic and the rest as runtime dependencies in `apps/ml/pyproject.toml`; add `tests/api/` and keep the toolchain test or replace it.
2. T-INF-003: the ML Dockerfile can `uv sync --frozen --no-dev` from `apps/ml/uv.lock`.
3. T-INF-004: CI runs the same uv commands for `apps/ml` and `ml-research`.

### Watch out for
- Run uv from inside `apps/ml` or `ml-research`; each has its own `.venv` and lockfile.
- After changing `apps/ml/pyproject.toml`, re-run `uv lock` in **both** projects (`ml-research` locks `apps/ml` as a path dependency).
- Keep `app/py.typed`, or mypy in `ml-research` fails with `import-untyped`.

### Proposed new tasks (out of scope here)
- Add `ml-research` steps to `tools/dev/verify.sh` (quick level, skipped while `ml-research/pyproject.toml` is absent): `cd ml-research && uv run ruff check . && uv run ruff format --check .`, `uv run mypy tests`, `uv run pytest -q` · DA-LEAD
