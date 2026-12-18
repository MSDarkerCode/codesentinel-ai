import { describe, expect, it } from "vitest";
import { loginErrorMessage } from "../lib/login-errors";

describe("login error codes (AUTH-02, AUTH-05, AUTH-06)", () => {
  it.each([
    ["state_mismatch", /expired or was changed/],
    ["unverified_email", /not verified/],
    ["account_disabled", /disabled/],
    ["access_denied", /cancelled/],
  ])("explains %s", (code, text) => {
    expect(loginErrorMessage(code)).toMatch(text);
  });

  it.each(["", undefined, null, 42, ["state_mismatch"]])("shows nothing for %j", (value) => {
    expect(loginErrorMessage(value)).toBeNull();
  });

  it.each(["<script>alert(1)</script>", "BANNED_USER", "__proto__", "constructor", "toString"])(
    "answers an unknown code (%s) with the generic message and never echoes it",
    (code) => {
      const message = loginErrorMessage(code);
      expect(message).toBe("We couldn't sign you in. Please try again.");
      expect(message).not.toContain(code);
    },
  );
});
