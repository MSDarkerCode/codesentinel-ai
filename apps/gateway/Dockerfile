# syntax=docker/dockerfile:1
# Gateway API image (DOCKER_ARCHITECTURE §2). Build from the repository root:
#   docker build -f apps/gateway/Dockerfile -t codesentinel-gateway:local .
# The worker (T-WRK-001) will reuse this image with a different command.

FROM node:26.15.0-slim AS base
# Node 25+ no longer bundles Corepack, so pnpm is installed at the version pinned in package.json.
RUN npm install --global pnpm@12.29.0 && npm cache clean --force
WORKDIR /repo

FROM base AS deps
COPY pnpm-lock.yaml pnpm-workspace.yaml package.json ./
COPY apps/gateway/package.json apps/gateway/
COPY packages/config/package.json packages/config/
COPY packages/contracts/package.json packages/contracts/
RUN pnpm install --frozen-lockfile --filter gateway...

FROM deps AS build
COPY packages ./packages
COPY apps/gateway apps/gateway
RUN pnpm --filter gateway build \
 && pnpm --filter gateway deploy --prod /out

FROM node:26.15.0-slim AS runtime
# Defaults mark an image built outside CI; the Gateway rejects empty values, so never leave them unset.
ARG GIT_SHA=0000000
ARG BUILT_AT=1970-01-01T00:00:00Z
ENV NODE_ENV=production \
    GIT_SHA=${GIT_SHA} \
    BUILT_AT=${BUILT_AT}
LABEL org.opencontainers.image.title="codesentinel-gateway" \
      org.opencontainers.image.revision=${GIT_SHA}
RUN useradd --system --uid 10001 --no-create-home app
WORKDIR /srv
COPY --from=build --chown=10001:10001 /out/package.json ./package.json
COPY --from=build --chown=10001:10001 /out/node_modules ./node_modules
COPY --from=build --chown=10001:10001 /out/dist ./dist
# Migrations run from source (checksummed as written): `node dist/data/migrate-cli.js up` in the deploy job.
COPY --from=build --chown=10001:10001 /out/migrations ./migrations
USER 10001
EXPOSE 8080
# Liveness only (DK-8): /readyz depends on Mongo, Redis and ML.
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --start-interval=1s \
  CMD ["node", "-e", "fetch(`http://127.0.0.1:${process.env.PORT ?? 8080}/healthz`).then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node", "dist/main.js"]
