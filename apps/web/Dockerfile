# syntax=docker/dockerfile:1
# Web image for local Docker Compose only; production runs on Vercel (DOCKER_ARCHITECTURE §1).
# Build from the repository root:
#   docker build -f apps/web/Dockerfile -t codesentinel-web:local .
# next/font/google downloads the fonts during `next build`, so the build needs network access.

FROM node:26.15.0-slim AS base
RUN npm install --global pnpm@12.29.0 && npm cache clean --force
WORKDIR /repo

FROM base AS deps
COPY pnpm-lock.yaml pnpm-workspace.yaml package.json ./
COPY apps/web/package.json apps/web/
COPY packages/config/package.json packages/config/
COPY packages/ui-tokens/package.json packages/ui-tokens/
RUN pnpm install --frozen-lockfile --filter web...

FROM deps AS build
ENV NEXT_TELEMETRY_DISABLED=1
COPY packages ./packages
COPY apps/web apps/web
RUN pnpm --filter web build \
 && pnpm --filter web deploy --prod /out

FROM base AS runtime
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1
RUN useradd --system --uid 10001 --create-home app
WORKDIR /srv
COPY --from=build --chown=10001:10001 /out/package.json ./package.json
COPY --from=build --chown=10001:10001 /out/node_modules ./node_modules
COPY --from=build --chown=10001:10001 /out/.next ./.next
USER 10001
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=3s --start-period=30s --start-interval=1s \
  CMD ["node", "-e", "fetch('http://127.0.0.1:3000/').then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node_modules/.bin/next", "start", "--hostname", "0.0.0.0", "--port", "3000"]
