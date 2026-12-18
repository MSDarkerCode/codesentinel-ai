// What the login page says for the `?error=` codes Better Auth and our hooks redirect with
// (AUTHENTICATION_FLOW §2, AUTH-02, AUTH-05, AUTH-06). Unknown codes get the generic message and the
// code is never echoed, so a crafted link cannot put text on the page.

const MESSAGES = {
  state_mismatch: "Your sign-in link expired or was changed. Please try again.",
  unverified_email:
    "Your Google account's email address is not verified. Verify it with Google, then try again.",
  account_disabled: "This account is disabled. Contact support if you think this is a mistake.",
  access_denied: "Sign-in was cancelled. You can try again whenever you like.",
} as const;

const GENERIC = "We couldn't sign you in. Please try again.";

export function loginErrorMessage(code: unknown): string | null {
  if (typeof code !== "string" || code === "") return null;
  return Object.hasOwn(MESSAGES, code) ? MESSAGES[code as keyof typeof MESSAGES] : GENERIC;
}
