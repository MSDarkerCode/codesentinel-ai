// BFF allow-list (FRONTEND_API_INTEGRATION §3.1). Anything not listed is refused with 403 before the
// Gateway is contacted. Matching is strict on purpose: the path is checked as raw text, so encoded,
// dotted, doubled or absolute-looking paths never match (SEC-16, threat T23).

export type Method = "GET" | "POST" | "PUT" | "PATCH" | "DELETE";
/** guest: anyone; guestFlag: guests only with `?guest=true`; user: signed in; admin: signed in with role admin. */
export type Access = "guest" | "guestFlag" | "user" | "admin";

type Entry = { methods: readonly Method[]; pattern: string; access: Access };

const ALL: readonly Method[] = ["GET", "POST", "PUT", "PATCH", "DELETE"];

// `:id` matches one ID segment; a trailing `**` matches one or more segments (admin only).
const ENTRIES: readonly Entry[] = [
  { methods: ["GET"], pattern: "/me", access: "user" },
  { methods: ["GET"], pattern: "/config", access: "guest" },
  { methods: ["POST"], pattern: "/analyze", access: "guestFlag" },
  { methods: ["GET"], pattern: "/scans", access: "user" },
  { methods: ["GET"], pattern: "/scans/:id", access: "user" },
  { methods: ["GET"], pattern: "/scans/:id/issues", access: "user" },
  { methods: ["GET"], pattern: "/scans/:id/code", access: "user" },
  { methods: ["GET"], pattern: "/scans/:id/diff", access: "user" },
  { methods: ["GET"], pattern: "/scans/:id/export", access: "user" },
  { methods: ["POST"], pattern: "/scans/:id/reevaluate", access: "user" },
  { methods: ["POST"], pattern: "/scans/:id/rescan", access: "user" },
  { methods: ["DELETE"], pattern: "/scans/:id", access: "user" },
  { methods: ["POST"], pattern: "/issues/:id/explain", access: "user" },
  { methods: ["PUT", "DELETE"], pattern: "/issues/:id/feedback", access: "user" },
  { methods: ["GET"], pattern: "/dashboard/summary", access: "user" },
  { methods: ["GET"], pattern: "/history/trends", access: "user" },
  { methods: ["GET"], pattern: "/insights/weaknesses", access: "user" },
  { methods: ["GET", "PATCH"], pattern: "/preferences", access: "user" },
  { methods: ["POST"], pattern: "/jobs", access: "user" },
  { methods: ["POST"], pattern: "/jobs/:id/cancel", access: "user" },
  { methods: ["POST"], pattern: "/jobs/:id/stream-token", access: "user" },
  { methods: ["POST"], pattern: "/uploads/token", access: "user" },
  { methods: ["GET"], pattern: "/jobs/:id", access: "user" },
  { methods: ["POST"], pattern: "/search/similar", access: "user" },
  { methods: ["GET"], pattern: "/integrations/github/install-url", access: "user" },
  { methods: ["GET"], pattern: "/integrations/github/repos", access: "user" },
  { methods: ["GET"], pattern: "/integrations/github/repos/:id/branches", access: "user" },
  { methods: ["PATCH"], pattern: "/integrations/github/repos/:id", access: "user" },
  { methods: ["DELETE"], pattern: "/account", access: "user" },
  { methods: ["DELETE"], pattern: "/account/stored-code", access: "user" },
  { methods: ["POST"], pattern: "/client-errors", access: "guest" },
  { methods: ["PUT"], pattern: "/assist/consent", access: "user" },
  { methods: ["PUT"], pattern: "/assist/interactions/:id/feedback", access: "user" },
  { methods: ["POST"], pattern: "/assist/stream-token", access: "user" },
  { methods: ["POST"], pattern: "/assist/summary", access: "user" },
  { methods: ALL, pattern: "/admin/**", access: "admin" },
];

/** Path segments are plain words or IDs: no dots, percent signs, slashes, backslashes or NUL. */
const SEGMENT = /^[A-Za-z0-9_-]{1,64}$/;
const MAX_SEGMENTS = 8;

export type Match =
  | {
      kind: "match";
      /** Pattern with `:id` placeholders: safe to log, never contains user input. */
      route: string;
      access: Access;
      /** The validated path, always starting with "/" and made of plain segments. */
      path: string;
    }
  | { kind: "denied" };

const DENIED: Match = { kind: "denied" };

function matches(pattern: readonly string[], segments: readonly string[]): boolean {
  const open = pattern.at(-1) === "**";
  if (open ? segments.length < pattern.length : segments.length !== pattern.length) return false;
  return pattern.every((part, i) => part === "**" || part === ":id" || part === segments[i]);
}

/**
 * Decide whether `method` + `rawPath` (the part after `/api/bff`, as sent, undecoded) may be proxied.
 * Never-proxied paths (`/jobs/:id/events`, `/uploads`, `/webhooks/*`, `/healthz`, `/metrics`,
 * streamed `/assist/*`) are simply absent from the table.
 */
export function matchRoute(method: string, rawPath: string): Match {
  if (!rawPath.startsWith("/") || rawPath.endsWith("/")) return DENIED;
  const segments = rawPath.slice(1).split("/");
  if (segments.length > MAX_SEGMENTS || !segments.every((s) => SEGMENT.test(s))) return DENIED;

  for (const entry of ENTRIES) {
    if (!entry.methods.includes(method as Method)) continue;
    if (matches(entry.pattern.slice(1).split("/"), segments)) {
      return {
        kind: "match",
        route: entry.pattern,
        access: entry.access,
        path: rawPath,
      };
    }
  }
  return DENIED;
}

export const UNSAFE_METHODS: ReadonlySet<string> = new Set(["POST", "PUT", "PATCH", "DELETE"]);
