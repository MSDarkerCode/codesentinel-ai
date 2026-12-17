// Error catalogue (ERROR_HANDLING §3.1–3.2, FR-SYS-02). A new code goes into ERROR_HANDLING and
// gateway.yaml first; test/unit/errors.test.ts keeps this list equal to the contract's ErrorCode.
import type { ZodError } from "zod";

export const ERROR_CODES = [
  "VALIDATION_ERROR",
  "MALFORMED_JSON",
  "UNAUTHENTICATED",
  "TOKEN_EXPIRED",
  "TOKEN_REUSED",
  "FORBIDDEN",
  "ACCOUNT_DISABLED",
  "NOT_FOUND",
  "CONFLICT",
  "IDEMPOTENCY_IN_PROGRESS",
  "PAYLOAD_TOO_LARGE",
  "UPLOAD_TOO_LARGE",
  "TOO_MANY_FILES",
  "UNSUPPORTED_LANGUAGE",
  "LANGUAGE_AMBIGUOUS",
  "PARSE_ERROR",
  "ZIP_UNSAFE",
  "NO_SUPPORTED_FILES",
  "IDEMPOTENCY_KEY_REUSED",
  "EXPLAIN_UNAVAILABLE",
  "RATE_LIMITED",
  "QUOTA_EXCEEDED",
  "GUEST_LIMIT_REACHED",
  "INTERNAL",
  "ML_UNAVAILABLE",
  "MODELS_NOT_READY",
  "ML_OVERLOADED",
  "DEPENDENCY_UNAVAILABLE",
  "GITHUB_UNAVAILABLE",
  "GITHUB_RATE_LIMITED",
  "ML_TIMEOUT",
  "UPSTREAM_TIMEOUT",
] as const;

export type ErrorCode = (typeof ERROR_CODES)[number];
export type ErrorDetails = Record<string, unknown>;

type CatalogEntry = {
  status: number;
  retryable: boolean;
  /** Plain-language message (EH-3). Built only from numbers the server set, never from input. */
  message: (details?: ErrorDetails) => string;
};

const fixed = (text: string) => () => text;

function positiveInt(details: ErrorDetails | undefined, key: string): number | undefined {
  const value = details?.[key];
  return Number.isInteger(value) && (value as number) > 0 ? (value as number) : undefined;
}

const ML_DOWN = "AI models are temporarily unavailable.";

export const CATALOG: Record<ErrorCode, CatalogEntry> = {
  VALIDATION_ERROR: { status: 400, retryable: false, message: fixed("Some fields are invalid.") },
  MALFORMED_JSON: {
    status: 400,
    retryable: false,
    message: fixed("The request could not be read."),
  },
  UNAUTHENTICATED: { status: 401, retryable: false, message: fixed("Please sign in again.") },
  TOKEN_EXPIRED: { status: 401, retryable: true, message: fixed("The access token has expired.") },
  TOKEN_REUSED: { status: 401, retryable: false, message: fixed("This token was already used.") },
  FORBIDDEN: { status: 403, retryable: false, message: fixed("You don't have access to this.") },
  ACCOUNT_DISABLED: {
    status: 403,
    retryable: false,
    message: fixed("This account is disabled. Contact support."),
  },
  NOT_FOUND: { status: 404, retryable: false, message: fixed("We couldn't find that.") },
  CONFLICT: {
    status: 409,
    retryable: false,
    message: fixed("This item changed. Refresh and try again."),
  },
  IDEMPOTENCY_IN_PROGRESS: {
    status: 409,
    retryable: true,
    message: fixed("The same request is still being processed."),
  },
  PAYLOAD_TOO_LARGE: {
    status: 413,
    retryable: false,
    // The snippet validator passes limitLines; the generic body limit has no snippet to talk about.
    message: (d) => {
      const lines = positiveInt(d, "limitLines");
      return lines
        ? `Snippet too large (max ${lines.toLocaleString("en-US")} lines). Try uploading files instead.`
        : "The request is too large.";
    },
  },
  UPLOAD_TOO_LARGE: {
    status: 413,
    retryable: false,
    message: fixed("Upload too large (max 10 MB zipped)."),
  },
  TOO_MANY_FILES: {
    status: 413,
    retryable: false,
    message: fixed("Too many files (max 50). Use a ZIP or a repository scan."),
  },
  UNSUPPORTED_LANGUAGE: {
    status: 422,
    retryable: false,
    message: fixed("This language isn't supported yet. Supported: C, C++, Python, JavaScript."),
  },
  LANGUAGE_AMBIGUOUS: {
    status: 422,
    retryable: false,
    message: fixed("Please confirm the language."),
  },
  PARSE_ERROR: {
    status: 422,
    retryable: false,
    message: (d) => {
      const line = positiveInt(d, "line");
      return line
        ? `We couldn't parse line ${line}. Check the syntax.`
        : "We couldn't parse this code. Check the syntax.";
    },
  },
  ZIP_UNSAFE: { status: 422, retryable: false, message: fixed("This archive can't be processed.") },
  NO_SUPPORTED_FILES: {
    status: 422,
    retryable: false,
    message: fixed("No supported source files found."),
  },
  IDEMPOTENCY_KEY_REUSED: {
    status: 422,
    retryable: false,
    message: fixed("This Idempotency-Key was already used for a different request."),
  },
  EXPLAIN_UNAVAILABLE: {
    status: 422,
    retryable: false,
    message: fixed("Paste the code again to see explanations."),
  },
  RATE_LIMITED: {
    status: 429,
    retryable: true,
    message: (d) => {
      const seconds = positiveInt(d, "retryAfter");
      return seconds
        ? `You're going a bit fast. Try again in ${seconds} s.`
        : "You're going a bit fast. Try again shortly.";
    },
  },
  QUOTA_EXCEEDED: {
    status: 429,
    retryable: true,
    message: fixed("Daily limit reached. It resets at 00:00 UTC."),
  },
  GUEST_LIMIT_REACHED: {
    status: 429,
    retryable: false,
    message: fixed("Sign in to keep analyzing; it's free."),
  },
  INTERNAL: {
    status: 500,
    retryable: true,
    message: fixed("Something went wrong on our side. Please try again."),
  },
  ML_UNAVAILABLE: { status: 503, retryable: true, message: fixed(ML_DOWN) },
  MODELS_NOT_READY: { status: 503, retryable: true, message: fixed(ML_DOWN) },
  ML_OVERLOADED: { status: 503, retryable: true, message: fixed(ML_DOWN) },
  DEPENDENCY_UNAVAILABLE: {
    status: 503,
    retryable: true,
    message: fixed("Service temporarily unavailable."),
  },
  GITHUB_UNAVAILABLE: {
    status: 502,
    retryable: true,
    message: fixed("GitHub isn't responding. We'll retry."),
  },
  GITHUB_RATE_LIMITED: {
    status: 503,
    retryable: true,
    message: fixed("GitHub rate limit reached; we'll resume automatically."),
  },
  ML_TIMEOUT: {
    status: 504,
    retryable: true,
    message: fixed("Analysis took too long. Please try again."),
  },
  UPSTREAM_TIMEOUT: { status: 504, retryable: true, message: fixed("The request timed out.") },
};

/** Thrown by modules and middleware; the error handler turns it into the envelope. */
export class AppError extends Error {
  readonly code: ErrorCode;
  readonly details: ErrorDetails | undefined;

  constructor(code: ErrorCode, details?: ErrorDetails, options?: { cause?: unknown }) {
    super(code, options);
    this.name = "AppError";
    this.code = code;
    this.details = details;
  }
}

export type FieldError = { path: string; issue: string; expected?: unknown[] };

/** At most this many field errors per response. */
export const MAX_FIELD_ERRORS = 20;
const SAFE_SEGMENT = /^[A-Za-z0-9_]{1,64}$/;

/**
 * Zod issues → `details.fields` (ERROR_HANDLING §2). Never echoes submitted values; path segments
 * that could be caller-chosen keys (anything outside [A-Za-z0-9_]) are masked as "*".
 */
export function toFieldErrors(err: ZodError, part?: string): FieldError[] {
  return err.issues.slice(0, MAX_FIELD_ERRORS).map((issue) => {
    const segments = issue.path.map((s) =>
      typeof s === "number" || SAFE_SEGMENT.test(String(s)) ? String(s) : "*",
    );
    const field: FieldError = {
      path: [...(part ? [part] : []), ...segments].join("."),
      issue: issue.code,
    };
    // Enum options come from the schema, not from the request, so they are safe to return.
    if (issue.code === "invalid_value") {
      field.expected = issue.values.filter((v) =>
        ["string", "number", "boolean"].includes(typeof v),
      );
    }
    return field;
  });
}
