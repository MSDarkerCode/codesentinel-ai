// Identifier helpers (BACKEND_ARCHITECTURE L-7: randomness comes from here).
import { randomBytes } from "node:crypto";

/** Same rule as the RequestId schema in gateway.yaml and the ML service. */
const REQUEST_ID = /^[A-Za-z0-9_-]{1,64}$/;

export function isValidRequestId(value: unknown): value is string {
  return typeof value === "string" && REQUEST_ID.test(value);
}

export function newRequestId(): string {
  return `req_${randomBytes(12).toString("hex")}`;
}
