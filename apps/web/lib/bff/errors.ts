// Error envelopes made by the BFF itself (ERROR_HANDLING §2, contract schema ErrorEnvelope).
// Messages are fixed text: no user input is echoed back.
import type { GatewayComponents } from "contracts";

type ErrorCode = GatewayComponents["schemas"]["ErrorCode"];

const CATALOGUE = {
  FORBIDDEN: { status: 403, message: "You don't have access to that.", retryable: false },
  UNAUTHENTICATED: { status: 401, message: "Please sign in again.", retryable: false },
  PAYLOAD_TOO_LARGE: { status: 413, message: "That request is too large.", retryable: false },
  VALIDATION_ERROR: { status: 400, message: "Some fields are invalid.", retryable: false },
  UPSTREAM_TIMEOUT: { status: 504, message: "The request timed out.", retryable: true },
  DEPENDENCY_UNAVAILABLE: {
    status: 503,
    message: "Service temporarily unavailable.",
    retryable: true,
  },
} as const satisfies Partial<
  Record<ErrorCode, { status: number; message: string; retryable: boolean }>
>;

export type BffErrorCode = keyof typeof CATALOGUE;

export function envelope(code: BffErrorCode, requestId: string): Response {
  const { status, message, retryable } = CATALOGUE[code];
  return Response.json(
    { error: { code, message, retryable, requestId } },
    { status, headers: { "Cache-Control": "no-store", "X-Request-Id": requestId } },
  );
}
