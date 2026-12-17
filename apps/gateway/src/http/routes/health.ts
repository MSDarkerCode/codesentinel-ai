// Operational routes outside /api/v1 (API_SPECIFICATION §2.8, gateway.yaml "operational").
import { Router } from "express";
import type { Config } from "../../config/env.ts";
import type { Readiness } from "../../modules/health/readiness.ts";
import { respond, send } from "../respond.ts";

export type HealthDeps = {
  config: Config;
  /** Shared, cached readiness result (readinessProbe). */
  readiness: () => Promise<Readiness>;
  /** Model set reported by the ML service; null until the ML client (T-GW-004) knows it. */
  modelSet: () => string | null;
};

export function healthRouter(deps: HealthDeps): Router {
  const router = Router();
  router.get("/healthz", (_req, res) => {
    send(res, respond.view({ status: "ok" }));
  });
  router.get("/readyz", async (_req, res) => {
    const readiness = await deps.readiness();
    send(res, respond.view(readiness.status, readiness.ready ? 200 : 503));
  });
  router.get("/version", (_req, res) => {
    const { sha, builtAt } = deps.config.build;
    send(res, respond.view({ sha, modelSet: deps.modelSet(), builtAt }));
  });
  return router;
}
