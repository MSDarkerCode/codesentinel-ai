import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Button } from "@/components/ui/button";

// UT-WEB-08: component states.

describe("UT-WEB-08 Button", () => {
  it("renders a button with the primary variant by default", () => {
    render(<Button>Save</Button>);
    const button = screen.getByRole("button", { name: "Save" });
    expect(button.className).toContain("bg-brand");
    expect(button.className).toContain("text-on-brand");
  });

  it.each([
    ["secondary", "border-line-strong"],
    ["ghost", "hover:bg-subtle"],
    ["destructive", "bg-danger"],
    ["link", "underline-offset-4"],
  ] as const)("renders the %s variant", (variant, expected) => {
    render(<Button variant={variant}>Action</Button>);
    expect(screen.getByRole("button").className).toContain(expected);
  });

  it("uses semibold labels on destructive buttons (dark-mode contrast rule)", () => {
    render(<Button variant="destructive">Delete</Button>);
    expect(screen.getByRole("button").className).toContain("font-semibold");
  });

  it("applies size classes and merges a caller class last", () => {
    render(
      <Button size="lg" className="px-2">
        Big
      </Button>,
    );
    const { className } = screen.getByRole("button");
    expect(className).toContain("h-11");
    expect(className).toContain("px-2");
    expect(className).not.toContain("px-6");
  });

  it("is not clickable when disabled", () => {
    render(<Button disabled>Wait</Button>);
    expect((screen.getByRole("button") as HTMLButtonElement).disabled).toBe(true);
  });

  it("renders its child element with asChild", () => {
    render(
      <Button asChild>
        <a href="/docs">Docs</a>
      </Button>,
    );
    const link = screen.getByRole("link", { name: "Docs" });
    expect(link.getAttribute("href")).toBe("/docs");
    expect(link.className).toContain("bg-brand");
  });
});
