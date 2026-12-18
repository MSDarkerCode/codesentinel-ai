// Constants shared by the auth server code and the proxy. No imports, so the proxy bundle stays small.

/** Cookie names become `cs.session_token`, or `__Secure-cs.session_token` over HTTPS. */
export const COOKIE_PREFIX = "cs";
/** Where Better Auth sends sign-in errors (`/login?error=…`, AUTHENTICATION_FLOW §2). */
export const LOGIN_PATH = "/login";
