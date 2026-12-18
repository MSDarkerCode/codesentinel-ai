"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";

type Props = {
  /** Where to land after sign-in: already checked on the server with `safeNext`. */
  next: string;
  /** Replaceable in tests; the browser's own navigation by default. */
  navigate?: (url: string) => void;
};

const start = (url: string) => window.location.assign(url);

/** Starts Google sign-in (POST /api/auth/sign-in/social, AUTHENTICATION_FLOW §2) and follows the provider URL. */
export function SignInButton({ next, navigate = start }: Props) {
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);

  async function signIn() {
    setPending(true);
    setFailed(false);
    try {
      const response = await fetch("/api/auth/sign-in/social", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ provider: "google", callbackURL: next }),
      });
      const body: unknown = await response.json().catch(() => null);
      const url = (body as { url?: unknown } | null)?.url;
      // Only follow an http(s) URL: never a `javascript:` or `data:` value.
      if (!response.ok || typeof url !== "string" || !/^https?:\/\//i.test(url)) {
        throw new Error("sign_in_failed");
      }
      navigate(url);
    } catch {
      setFailed(true);
      setPending(false);
    }
  }

  return (
    <div className="space-y-3">
      <Button
        size="lg"
        className="w-full"
        onClick={() => void signIn()}
        disabled={pending}
        aria-busy={pending}
      >
        {pending ? "Redirecting to Google…" : "Sign in with Google"}
      </Button>
      {failed && (
        <p role="alert" className="text-sm text-danger">
          We couldn&rsquo;t start sign-in. Please try again.
        </p>
      )}
    </div>
  );
}
