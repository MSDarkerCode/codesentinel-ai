import { TriangleAlert } from "lucide-react";
import type { Metadata } from "next";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { SignInButton } from "@/components/sign-in-button";
import { getAuth } from "@/lib/auth";
import { safeNext } from "@/lib/auth-redirect";
import { loginErrorMessage } from "@/lib/login-errors";

export const metadata: Metadata = { title: "Sign in", robots: { index: false, follow: false } };
export const dynamic = "force-dynamic";

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

const first = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value);

export default async function LoginPage({ searchParams }: { searchParams: SearchParams }) {
  const params = await searchParams;
  // `next` is only ever followed when it is a same-origin relative path (FS-7, AUTH-07).
  const next = safeNext(first(params.next));

  // A signed-in user has nothing to do here (ROUTING_SPECIFICATION §4.1).
  const session = await getAuth().api.getSession({ headers: await headers() });
  if (session) redirect(next);

  const error = loginErrorMessage(first(params.error));

  return (
    <main
      id="main"
      className="mx-auto flex min-h-dvh max-w-md flex-col justify-center gap-6 px-6 py-10"
    >
      <div className="space-y-2">
        <h1 className="text-2xl font-semibold">Sign in to CodeSentinel AI</h1>
        <p className="text-fg-muted">
          Use your Google account to save scans, see your history and keep your preferences. We only
          ask for your name, email address and avatar.
        </p>
      </div>
      {error && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-md border border-line-strong bg-sev-high-tint p-3 text-sev-high-text"
        >
          <TriangleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
          <p>{error}</p>
        </div>
      )}
      <SignInButton next={next} />
    </main>
  );
}
