// Security headers and CORS (BACKEND_ARCHITECTURE §5 #4, API_RESPONSE_FORMAT §4).
import cors from "cors";
import type { RequestHandler } from "express";
import helmet from "helmet";
import type { Config } from "../../config/env.ts";
import { REQUEST_ID_HEADER } from "./requestId.ts";

/** Response headers the Web may read on cross-origin calls (SSE, uploads). */
const EXPOSED_HEADERS = [
  REQUEST_ID_HEADER,
  "Retry-After",
  "RateLimit-Limit",
  "RateLimit-Remaining",
  "RateLimit-Reset",
];

/** User data is never cached by browsers or proxies. */
const noStore: RequestHandler = (_req, res, next) => {
  res.set("Cache-Control", "no-store");
  next();
};

export function security(config: Config): RequestHandler[] {
  return [
    helmet(),
    cors({ origin: config.publicWebOrigin, exposedHeaders: EXPOSED_HEADERS }),
    noStore,
  ];
}
