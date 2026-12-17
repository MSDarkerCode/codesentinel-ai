import Link from "next/link";

export default function NotFound() {
  return (
    <main id="main" className="mx-auto max-w-xl px-6 py-24">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="mt-2 text-base text-fg-muted">
        This page does not exist. Check the address or go back to the home page.
      </p>
      <Link href="/" className="mt-6 inline-block text-brand underline-offset-4 hover:underline">
        Go to the home page
      </Link>
    </main>
  );
}
