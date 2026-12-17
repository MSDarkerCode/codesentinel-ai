import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import Home from "@/app/page";
import NotFound from "@/app/not-found";

// next/font/google needs the Next compiler; stub it with the shape the layout reads.
vi.mock("next/font/google", () => ({
  Inter: () => ({ variable: "inter-var" }),
  JetBrains_Mono: () => ({ variable: "jetbrains-var" }),
}));

const { default: RootLayout } = await import("@/app/layout");

// UT-WEB-08: page structure and accessibility landmarks (DESIGN_SYSTEM §7).

describe("UT-WEB-08 root layout", () => {
  const tree = RootLayout({ children: <p>child</p> });

  it("sets the language, font variables and hydration guard on <html>", () => {
    expect(tree.type).toBe("html");
    expect(tree.props.lang).toBe("en");
    expect(tree.props.suppressHydrationWarning).toBe(true);
    expect(tree.props.className).toContain("inter-var");
    expect(tree.props.className).toContain("jetbrains-var");
  });
});

describe("UT-WEB-08 home page", () => {
  it("has a main landmark that the skip link can target", () => {
    render(<Home />);
    const main = screen.getByRole("main");
    expect(main.id).toBe("main");
    expect(screen.getByRole("banner")).toBeTruthy();
  });

  it("shows every severity with an icon and a text label (DP-2)", () => {
    render(<Home />);
    for (const label of ["Critical", "High", "Medium", "Low", "Fixed"]) {
      const item = screen.getByText(label).closest("li");
      expect(item, label).not.toBeNull();
      expect(item?.querySelector("svg"), `${label} icon`).not.toBeNull();
    }
  });

  it("direct-labels the three models", () => {
    render(<Home />);
    for (const label of ["CodeBERT", "XGBoost", "Gradient Boosting"]) {
      expect(screen.getByText(label)).toBeTruthy();
    }
  });

  it("renders a heading outline starting at one h1", () => {
    render(<Home />);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
  });
});

describe("UT-WEB-08 not-found page", () => {
  it("explains what happened and links home", () => {
    render(<NotFound />);
    expect(screen.getByRole("heading", { name: "Page not found" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "Go to the home page" }).getAttribute("href")).toBe(
      "/",
    );
  });
});
