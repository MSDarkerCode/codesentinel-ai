import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { SignInButton } from "../components/sign-in-button";
import { SignOutButton } from "../components/sign-out-button";

afterEach(() => vi.unstubAllGlobals());

function stubFetch(respond: () => Response | Promise<Response>) {
  const spy = vi.fn(async (_url: string, _init?: RequestInit) => respond());
  vi.stubGlobal("fetch", spy);
  return spy;
}

describe("US-001 sign-in button", () => {
  it("starts Google sign-in for the requested page and follows the provider URL", async () => {
    const fetchSpy = stubFetch(() =>
      Response.json({ url: "https://accounts.google.com/o/oauth2/v2/auth?x=1", redirect: true }),
    );
    const navigate = vi.fn();
    render(<SignInButton next="/history?page=2" navigate={navigate} />);

    fireEvent.click(screen.getByRole("button", { name: "Sign in with Google" }));

    await waitFor(() =>
      expect(navigate).toHaveBeenCalledWith("https://accounts.google.com/o/oauth2/v2/auth?x=1"),
    );
    const [url, init] = fetchSpy.mock.calls[0] ?? [];
    expect(url).toBe("/api/auth/sign-in/social");
    expect(init).toMatchObject({ method: "POST", credentials: "same-origin" });
    expect(JSON.parse(String(init?.body))).toEqual({
      provider: "google",
      callbackURL: "/history?page=2",
    });
  });

  it("disables itself while the request runs, so a double click starts one sign-in", async () => {
    let finish: (r: Response) => void = () => undefined;
    const fetchSpy = stubFetch(() => new Promise<Response>((resolve) => (finish = resolve)));
    render(<SignInButton next="/dashboard" navigate={vi.fn()} />);

    const button = screen.getByRole("button", { name: "Sign in with Google" });
    fireEvent.click(button);
    fireEvent.click(button);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    expect(
      (screen.getByRole("button", { name: /Redirecting/ }) as HTMLButtonElement).disabled,
    ).toBe(true);
    finish(Response.json({ url: "https://accounts.google.com/" }));
  });

  it.each([
    ["a server error", () => Response.json({}, { status: 500 })],
    ["a body without a URL", () => Response.json({ redirect: true })],
    ["a javascript: URL", () => Response.json({ url: "javascript:alert(1)" })],
    ["a data: URL", () => Response.json({ url: "data:text/html,x" })],
    ["a relative URL", () => Response.json({ url: "/elsewhere" })],
    ["a non-JSON body", () => new Response("<html>", { status: 200 })],
  ])("shows an error and stays usable after %s", async (_name, respond) => {
    stubFetch(respond);
    const navigate = vi.fn();
    render(<SignInButton next="/dashboard" navigate={navigate} />);

    fireEvent.click(screen.getByRole("button", { name: "Sign in with Google" }));

    expect((await screen.findByRole("alert")).textContent).toMatch(/couldn.t start sign-in/i);
    expect(navigate).not.toHaveBeenCalled();
    expect(
      (screen.getByRole("button", { name: "Sign in with Google" }) as HTMLButtonElement).disabled,
    ).toBe(false);
  });

  it("shows an error when the network fails", async () => {
    stubFetch(() => Promise.reject(new TypeError("offline")));
    render(<SignInButton next="/dashboard" navigate={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: "Sign in with Google" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
  });
});

describe("AUTH-08 sign-out button", () => {
  it("ends the session and leaves with a full page load to the landing page", async () => {
    const fetchSpy = stubFetch(() => Response.json({ success: true }));
    const navigate = vi.fn();
    render(<SignOutButton navigate={navigate} />);

    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

    await waitFor(() => expect(navigate).toHaveBeenCalledWith("/"));
    const [url, init] = fetchSpy.mock.calls[0] ?? [];
    expect(url).toBe("/api/auth/sign-out");
    expect(init).toMatchObject({ method: "POST", credentials: "same-origin" });
  });

  it("stays on the page and says so when sign-out fails", async () => {
    stubFetch(() => Response.json({}, { status: 500 }));
    const navigate = vi.fn();
    render(<SignOutButton navigate={navigate} />);

    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

    expect((await screen.findByRole("alert")).textContent).toMatch(/couldn.t sign out/i);
    expect(navigate).not.toHaveBeenCalled();
    expect((screen.getByRole("button", { name: "Sign out" }) as HTMLButtonElement).disabled).toBe(
      false,
    );
  });

  it("disables itself while signing out", async () => {
    let finish: (r: Response) => void = () => undefined;
    const fetchSpy = stubFetch(() => new Promise<Response>((resolve) => (finish = resolve)));
    render(<SignOutButton navigate={vi.fn()} />);
    const button = screen.getByRole("button", { name: "Sign out" });
    fireEvent.click(button);
    fireEvent.click(button);
    expect(fetchSpy).toHaveBeenCalledTimes(1);
    finish(Response.json({}));
  });
});
