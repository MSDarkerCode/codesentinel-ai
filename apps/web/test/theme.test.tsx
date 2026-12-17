import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ThemeProvider } from "@/components/theme-provider";
import { ThemeToggle } from "@/components/theme-toggle";
import { mockSystemTheme } from "./setup";

// UT-WEB-08: theme provider and toggle render their states; data-theme follows the choice.

function renderToggle() {
  return render(
    <ThemeProvider>
      <ThemeToggle />
    </ThemeProvider>,
  );
}

const html = () => document.documentElement;

describe("UT-WEB-08 theme provider and toggle", () => {
  it("follows a light OS when nothing is stored", () => {
    mockSystemTheme(false);
    renderToggle();
    expect(html().getAttribute("data-theme")).toBe("light");
    expect(screen.getByRole("button", { name: "System" }).getAttribute("aria-pressed")).toBe(
      "true",
    );
  });

  it("follows a dark OS when nothing is stored", () => {
    mockSystemTheme(true);
    renderToggle();
    expect(html().getAttribute("data-theme")).toBe("dark");
  });

  it("keeps Light when chosen on a dark OS", () => {
    mockSystemTheme(true);
    renderToggle();
    fireEvent.click(screen.getByRole("button", { name: "Light" }));
    expect(html().getAttribute("data-theme")).toBe("light");
    expect(localStorage.getItem("theme")).toBe("light");
    expect(screen.getByRole("button", { name: "Light" }).getAttribute("aria-pressed")).toBe("true");
    expect(screen.getByRole("button", { name: "System" }).getAttribute("aria-pressed")).toBe(
      "false",
    );
  });

  it("keeps Dark when chosen on a light OS", () => {
    mockSystemTheme(false);
    renderToggle();
    fireEvent.click(screen.getByRole("button", { name: "Dark" }));
    expect(html().getAttribute("data-theme")).toBe("dark");
  });

  it("returns to the OS theme when System is chosen again", () => {
    mockSystemTheme(true);
    renderToggle();
    fireEvent.click(screen.getByRole("button", { name: "Light" }));
    fireEvent.click(screen.getByRole("button", { name: "System" }));
    expect(html().getAttribute("data-theme")).toBe("dark");
  });

  it("restores a stored theme on the next render", () => {
    localStorage.setItem("theme", "dark");
    renderToggle();
    expect(html().getAttribute("data-theme")).toBe("dark");
    expect(screen.getByRole("button", { name: "Dark" }).getAttribute("aria-pressed")).toBe("true");
  });

  it("labels the group and hides decorative icons from assistive technology", () => {
    renderToggle();
    expect(screen.getByRole("group", { name: "Theme" })).toBeTruthy();
    for (const svg of document.querySelectorAll("svg")) {
      expect(svg.getAttribute("aria-hidden")).toBe("true");
    }
  });
});
