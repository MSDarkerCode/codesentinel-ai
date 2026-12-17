import { cleanup } from "@testing-library/react";
import { afterEach, beforeEach, vi } from "vitest";

/** Installs a controllable `prefers-color-scheme` for jsdom, which has no matchMedia. */
export function mockSystemTheme(dark: boolean): void {
  vi.stubGlobal(
    "matchMedia",
    vi.fn((query: string) => ({
      matches: query.includes("prefers-color-scheme: dark") ? dark : false,
      media: query,
      addEventListener: vi.fn(),
      removeEventListener: vi.fn(),
      addListener: vi.fn(),
      removeListener: vi.fn(),
      dispatchEvent: vi.fn(),
      onchange: null,
    })),
  );
}

// Server-side tests opt into the node environment (`@vitest-environment node`) and have no DOM.
const hasDom = typeof document !== "undefined";

beforeEach(() => {
  if (hasDom) mockSystemTheme(false);
});

afterEach(() => {
  if (hasDom) {
    cleanup();
    localStorage.clear();
    document.documentElement.removeAttribute("data-theme");
    document.documentElement.removeAttribute("style");
  }
  vi.unstubAllGlobals();
});
