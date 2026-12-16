---
paths:
  - "infra/**"
  - ".github/**"
  - "**/Dockerfile"
  - "**/docker-compose*.yml"
---
# Infra rules

- Read first: docs/operations/DOCKER_ARCHITECTURE.md, CI_CD_PIPELINE.md, ENVIRONMENT_CONFIGURATION.md, DEPLOYMENT.md.
- Images are multi-stage, non-root, pinned; no secrets in images, build args or logs.
- Workflow actions pinned by SHA with minimal `permissions`; prod deploy needs the owner's approval.
- Every new env var goes into `.env.example` (name + comment only) and the env schema of each service that reads it.
- Never create cloud accounts or paste real secrets; list required secret names for the owner instead.
