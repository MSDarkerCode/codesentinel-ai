"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";

type Props = {
  /** Replaceable in tests; the browser's own navigation by default. */
  navigate?: (url: string) => void;
};

const go = (url: string) => window.location.assign(url);

/**
 * Ends the session (POST /api/auth/sign-out: session removed from MongoDB and Redis, cookie cleared)
 * and leaves with a full page load, which drops every in-memory cache and the unsaved draft
 * (STATE_MANAGEMENT §8, AUTH-08). The page shell (T-WEB-002) places it.
 */
export function SignOutButton({ navigate = go }: Props) {
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);

  async function signOut() {
    setPending(true);
    setFailed(false);
    try {
      const response = await fetch("/api/auth/sign-out", {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      if (!response.ok) throw new Error("sign_out_failed");
      navigate("/");
    } catch {
      setFailed(true);
      setPending(false);
    }
  }

  return (
    <>
      <Button variant="ghost" onClick={() => void signOut()} disabled={pending} aria-busy={pending}>
        {pending ? "Signing out…" : "Sign out"}
      </Button>
      {failed && (
        <span role="alert" className="text-sm text-danger">
          Couldn&rsquo;t sign out. Please try again.
        </span>
      )}
    </>
  );
}
