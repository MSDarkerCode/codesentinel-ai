# syntax=docker/dockerfile:1
# T-INF-005 hosting spike image: apps/ml skeleton + dummy ~150 MB ONNX model. Not a production image
# (that is T-INF-003's apps/ml/Dockerfile). Build context is the repository root:
#   docker build -f infra/spikes/ml-host/Dockerfile -t cs-ml-spike .

# --- Stage 1: generate the dummy model (onnx is needed only here)
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS model
COPY infra/spikes/ml-host/model-requirements.txt /tmp/model-requirements.txt
RUN pip install --no-cache-dir --require-hashes -r /tmp/model-requirements.txt
COPY infra/spikes/ml-host/make_model.py /tmp/make_model.py
RUN python /tmp/make_model.py /tmp/dummy.onnx

# --- Stage 2: runtime
FROM python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7 AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.13.16@sha256:492bbd8e3e2c99944a4c1d7b27710e89394d969552b744997797029223094c09 /uv /bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/srv/venv \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv/ml
COPY apps/ml/pyproject.toml apps/ml/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY infra/spikes/ml-host/requirements.txt /tmp/spike-requirements.txt
RUN uv pip install --python /srv/venv/bin/python --require-hashes -r /tmp/spike-requirements.txt \
    && rm /tmp/spike-requirements.txt
COPY apps/ml/app ./app
COPY infra/spikes/ml-host/spike_app.py ./spike_app.py
COPY --from=model /tmp/dummy.onnx /srv/model/dummy.onnx

RUN useradd --system --uid 10001 --no-create-home spike
USER 10001
ENV PATH=/srv/venv/bin:$PATH \
    PORT=8000 \
    WEB_CONCURRENCY=1
EXPOSE 8000
# Hosts set PORT; WEB_CONCURRENCY = worker processes (each loads its own model copy).
CMD ["sh", "-c", "exec uvicorn spike_app:app --host 0.0.0.0 --port \"$PORT\" --workers \"$WEB_CONCURRENCY\" --no-access-log"]
