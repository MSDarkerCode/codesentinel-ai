# ML hosting spike (T-INF-005)

Measurement harness for choosing the ML container host. **Spike only:** never deploy this image beyond a measurement run, and never copy it as the pattern for the real `apps/ml` image (T-INF-003). Report: [docs/delivery/spikes/T-INF-005-hosting.md](../../../docs/delivery/spikes/T-INF-005-hosting.md).

| File | Purpose |
|---|---|
| `Dockerfile` (+ `Dockerfile.dockerignore`) | `apps/ml` skeleton + ONNX Runtime + dummy 150 MB model; non-root; probes off unless `SPIKE_PROBES=1` |
| `make_model.py` | Builds the seeded dummy model at image build time |
| `spike_app.py` | Wraps the real ML app; adds `/spike/{ready,stats,infer}` (optional `SPIKE_TOKEN` header) |
| `measure.py` | `boot` / `warm` / `wake` measurements; prints JSON without URLs or tokens |
| `run_local.sh` | Runs the image under Docker memory/CPU limits; writes `results/local.jsonl` |
| `requirements*.txt` | Hash-pinned spike-only dependencies (compiled from the `.in` files with `uv pip compile --generate-hashes`) |
| `results/` | Measured data used by the report |

```bash
# from the repo root
docker build -f infra/spikes/ml-host/Dockerfile -t cs-ml-spike:local .
infra/spikes/ml-host/run_local.sh
# lint (spike code is outside the service packages)
uv run --project apps/ml ruff check --config apps/ml/pyproject.toml infra/spikes/ml-host
```
