// Server-side minting of the Gateway JWT (AUTHENTICATION §4.1, AUTHENTICATION_FLOW §3). Called by
// Server Components and the BFF (T-WEB-004), never exposed over HTTP: /api/auth/token is disabled.
import { getAuth, type Auth } from "./auth";

/** The user's 5-minute Gateway JWT for this request's session, or null when signed out. */
export async function mintGatewayToken(
  headers: Headers,
  auth: Pick<Auth, "api"> = getAuth(),
): Promise<string | null> {
  try {
    const result = await auth.api.getToken({ headers });
    return result.token;
  } catch (error) {
    // No session: Better Auth answers 401. Anything else is a real failure.
    if (error instanceof Error && "statusCode" in error && error.statusCode === 401) return null;
    throw error;
  }
}
