// Express app and the global middleware chain (BACKEND_ARCHITECTURE §5, §5.1). OpenTelemetry joins
// after requestId in T-OBS-001; per-route middleware comes with the route registry (T-GW-002).
import express, { type Express, type Router } from "express";
import type { Config } from "./config/env.ts";
import { errorHandler, notFound } from "./http/middleware/error.ts";
import { httpLogger, markMount } from "./http/middleware/httpLogger.ts";
import { requestId } from "./http/middleware/requestId.ts";
import { security } from "./http/middleware/security.ts";
import { healthRouter, type HealthDeps } from "./http/routes/health.ts";
import type { Logger } from "./lib/logger.ts";

/** JSON request bodies on /api/v1 (BACKEND_ARCHITECTURE §5 #5). */
const JSON_BODY_LIMIT = "256kb";

export type Deps = HealthDeps & { config: Config; logger: Logger };

/** `v1Routers` are mounted under /api/v1 behind the JSON body parser. */
export function createApp(deps: Deps, v1Routers: Router[] = []): Express {
  const app = express();
  app.disable("x-powered-by");
  // Production mode whatever NODE_ENV says: Express's fallback handler then never sends stacks.
  app.set("env", "production");
  app.set("trust proxy", deps.config.trustProxyHops);
  app.use(requestId(), httpLogger(deps.logger), ...security(deps.config));
  app.use(healthRouter(deps));
  app.use("/api/v1", markMount(), express.json({ limit: JSON_BODY_LIMIT }), ...v1Routers);
  app.use(notFound(), errorHandler());
  return app;
}
