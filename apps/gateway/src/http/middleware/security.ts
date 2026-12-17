// Security headers and CORS (SECURITY §4.2–4.3, BACKEND_ARCHITECTURE §5 #4, API_RESPONSE_FORMAT §4).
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

/** Request headers the Web sends on upload POSTs (tokens are explicit, no cookies). */
const ALLOWED_HEADERS = ["Authorization", "Content-Type", "Idempotency-Key", REQUEST_ID_HEADER];

/** User data is never cached by browsers or proxies; runs first so preflights carry it too. */
const noStore: RequestHandler = (_req, res, next) => {
  res.set("Cache-Control", "no-store");
  next();
};

const permissionsPolicy: RequestHandler = (_req, res, next) => {
  res.set("Permissions-Policy", "camera=(), microphone=(), geolocation=()");
  next();
};

export function security(config: Config): RequestHandler[] {
  return [
    noStore,
    helmet({
      // The Gateway serves JSON only (SECURITY §4.2 "Gateway CSP").
      contentSecurityPolicy: {
        useDefaults: false,
        directives: { defaultSrc: ["'none'"], frameAncestors: ["'none'"] },
      },
      // SSE routes switch to no-referrer when they arrive (T-GW-011).
      referrerPolicy: { policy: "strict-origin-when-cross-origin" },
    }),
    permissionsPolicy,
    // An array origin answers only matching origins; a foreign origin gets no CORS headers (SP-03).
    // The route registry (T-GW-002) narrows CORS to the SSE and upload routes (SECURITY §4.3).
    cors({
      origin: [config.publicWebOrigin],
      methods: ["GET", "POST"],
      allowedHeaders: ALLOWED_HEADERS,
      exposedHeaders: EXPOSED_HEADERS,
    }),
  ];
}
