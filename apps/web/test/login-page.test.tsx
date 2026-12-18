import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const getSession = vi.fn();
vi.mock("@/lib/auth", () => ({ getAuth: () => ({ api: { getSession } }) }));
vi.mock("next/headers", () => ({
  headers: async () => new Headers({ cookie: "cs.session_token=x" }),
}));
vi.mock("next/navigation", () => ({
  redirect: (to: string) => {
    throw new Error(`NEXT_REDIRECT ${to}`);
  },
}));

const { default: LoginPage } = await import("../app/(auth)/login/page");

type Params = Record<string, string | string[] | undefined>;
const renderPage = async (params: Params = {}) =>
  render(await LoginPage({ searchParams: Promise.resolve(params) }));

beforeEach(() => getSession.mockResolvedValue(null));
afterEach(() => {
  getSession.mockReset();
  vi.unstubAllGlobals();
});

describe("US-001 login page", () => {
  it("offers Google sign-in and says what is asked for", async () => {
    await renderPage();
    expect(screen.getByRole("heading", { level: 1, name: /sign in/i })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Sign in with Google" })).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it.each([
    ["state_mismatch", /expired or was changed/],
    ["unverified_email", /not verified/],
    ["account_disabled", /disabled/],
  ])("AUTH-02/05/06 explains ?error=%s", async (error, text) => {
    await renderPage({ error });
    expect(screen.getByRole("alert").textContent).toMatch(text);
  });

  it("never echoes an unknown error code onto the page", async () => {
    const { container } = await renderPage({ error: "<img src=x onerror=alert(1)>" });
    expect(screen.getByRole("alert").textContent).toBe(
      "We couldn't sign you in. Please try again.",
    );
    expect(container.innerHTML).not.toContain("onerror");
  });

  it("uses the first value when a parameter is repeated", async () => {
    await renderPage({ error: ["account_disabled", "state_mismatch"] });
    expect(screen.getByRole("alert").textContent).toMatch(/disabled/);
  });
});

describe("FR-AUTH-04 return-to", () => {
  // The call fails on purpose: only the requested callbackURL matters, and jsdom cannot navigate.
  const startedWith = async () => {
    const fetchSpy = vi.fn(async () => Response.json({}, { status: 500 }));
    vi.stubGlobal("fetch", fetchSpy);
    fireEvent.click(screen.getByRole("button", { name: "Sign in with Google" }));
    await waitFor(() => expect(fetchSpy).toHaveBeenCalled());
    const [, init] = fetchSpy.mock.calls[0] as unknown as [string, RequestInit];
    return (JSON.parse(String(init.body)) as { callbackURL: string }).callbackURL;
  };

  it("sends the user back to the page they asked for, query string included", async () => {
    await renderPage({ next: "/history?page=2&severity=high" });
    expect(await startedWith()).toBe("/history?page=2&severity=high");
  });

  it("defaults to /dashboard", async () => {
    await renderPage();
    expect(await startedWith()).toBe("/dashboard");
  });

  it.each([
    "https://evil.example",
    "//evil.example",
    "/\\evil.example",
    "%2F%2Fevil.example",
    "%252F%252Fevil.example",
    "javascript:alert(1)",
    "evil.example",
    "/ok\r\nSet-Cookie: x=1",
    "",
  ])("AUTH-07 / FS-7 ignores the hostile next value %j", async (next) => {
    await renderPage({ next });
    expect(await startedWith()).toBe("/dashboard");
  });
});

describe("signed-in visitors (ROUTING_SPECIFICATION §4.1)", () => {
  beforeEach(() => getSession.mockResolvedValue({ user: { id: "u1" } }));

  it("redirects to a safe next", async () => {
    await expect(renderPage({ next: "/history?page=2" })).rejects.toThrow(
      "NEXT_REDIRECT /history?page=2",
    );
  });

  it("redirects to /dashboard without next, and for an unsafe next", async () => {
    await expect(renderPage()).rejects.toThrow("NEXT_REDIRECT /dashboard");
    await expect(renderPage({ next: "//evil.example" })).rejects.toThrow(
      "NEXT_REDIRECT /dashboard",
    );
    await expect(renderPage({ next: "https://evil.example" })).rejects.toThrow(
      "NEXT_REDIRECT /dashboard",
    );
  });

  it("reads the session from the request's cookies", async () => {
    await expect(renderPage()).rejects.toThrow();
    const [{ headers }] = getSession.mock.calls[0] as [{ headers: Headers }];
    expect(headers.get("cookie")).toBe("cs.session_token=x");
  });
});
