// L1 route protection (ROUTING_SPECIFICATION §4, FR-AUTH-04): an optimistic check that sends a request
// for an app page without a session cookie to /login?next=<path>. It does not prove the session is
// valid; the authoritative check is the server-side `requireSession()` of the (app) layout (L2) and
// the Gateway (L3). The cookie is only looked for, never trusted.
import { getSessionCookie } from "better-auth/cookies";
import { NextResponse, type NextRequest } from "next/server";
import { COOKIE_PREFIX, LOGIN_PATH } from "./lib/auth-paths";

/** Pages behind sign-in (ROUTING_SPECIFICATION §2, group `app`). */
const PROTECTED = /^\/(dashboard|analyze|scans|history|insights|repos|search|settings|admin)(\/|$)/;

export function proxy(request: NextRequest): NextResponse {
  const { pathname, search } = request.nextUrl;
  if (!PROTECTED.test(pathname) || getSessionCookie(request, { cookiePrefix: COOKIE_PREFIX })) {
    return NextResponse.next();
  }
  const login = new URL(LOGIN_PATH, request.url);
  login.searchParams.set("next", pathname + search);
  const response = NextResponse.redirect(login, 307);
  response.headers.set("Cache-Control", "no-store");
  return response;
}

// Everything except Next internals, Better Auth's own routes, the BFF (it answers 401 itself) and files.
export const config = { matcher: ["/((?!_next/|api/|.*\\..*).*)"] };
