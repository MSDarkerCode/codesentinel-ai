# syntax=docker/dockerfile:1
# ML service image (DOCKER_ARCHITECTURE §1). Build from the repository root:
#   docker build -f apps/ml/Dockerfile -t codesentinel-ml:local .
# The verified model set is baked in by T-MLS-004 (MODEL_SET build arg); this skeleton has none.

FROM ghcr.io/astral-sh/uv:0.13.16 AS uv

FROM python:3.13.18-slim AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never
WORKDIR /srv
COPY apps/ml/pyproject.toml apps/ml/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY apps/ml/app ./app

FROM python:3.13.18-slim AS runtime
ARG GIT_SHA=0000000
ENV PATH="/srv/.venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
LABEL org.opencontainers.image.title="codesentinel-ml" \
      org.opencontainers.image.revision=${GIT_SHA}
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /srv
COPY --from=build --chown=10001:10001 /srv/.venv ./.venv
COPY --from=build --chown=10001:10001 /srv/app ./app
USER 10001
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --start-interval=1s \
  CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).status == 200 else 1)"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
