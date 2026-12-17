import {
  Brain,
  CircleAlert,
  CircleCheck,
  GitBranch,
  Info,
  OctagonAlert,
  TriangleAlert,
  Trees,
  type LucideIcon,
} from "lucide-react";
import { ThemeToggle } from "@/components/theme-toggle";
import { Button } from "@/components/ui/button";

// Placeholder home page for the skeleton (T-WEB-001): it shows the design tokens in the active
// theme. The marketing page and app shell replace it in later tasks.

const severities: { label: string; Icon: LucideIcon; chip: string }[] = [
  { label: "Critical", Icon: OctagonAlert, chip: "bg-sev-critical-tint text-sev-critical-text" },
  { label: "High", Icon: TriangleAlert, chip: "bg-sev-high-tint text-sev-high-text" },
  { label: "Medium", Icon: CircleAlert, chip: "bg-sev-medium-tint text-sev-medium-text" },
  { label: "Low", Icon: Info, chip: "bg-sev-low-tint text-sev-low-text" },
  { label: "Fixed", Icon: CircleCheck, chip: "bg-sev-success-tint text-sev-success-text" },
];

const models: { label: string; Icon: LucideIcon; swatch: string }[] = [
  { label: "CodeBERT", Icon: Brain, swatch: "bg-model-codebert" },
  { label: "XGBoost", Icon: Trees, swatch: "bg-model-xgboost" },
  { label: "Gradient Boosting", Icon: GitBranch, swatch: "bg-model-gboost" },
];

const surfaces = [
  { label: "Page", className: "bg-page" },
  { label: "Surface", className: "bg-surface" },
  { label: "Raised", className: "bg-raised" },
  { label: "Subtle", className: "bg-subtle" },
];

const riskRamp = [
  "bg-[var(--risk-1)]",
  "bg-[var(--risk-2)]",
  "bg-[var(--risk-3)]",
  "bg-[var(--risk-4)]",
  "bg-[var(--risk-5)]",
  "bg-[var(--risk-6)]",
  "bg-[var(--risk-7)]",
];

export default function Home() {
  return (
    <>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex h-14 max-w-[1440px] items-center justify-between px-6">
          <span className="text-lg font-semibold">CodeSentinel AI</span>
          <ThemeToggle />
        </div>
      </header>
      <main id="main" className="mx-auto max-w-[1440px] space-y-10 px-6 py-10">
        <section>
          <h1 className="text-2xl font-semibold">Design tokens</h1>
          <p className="mt-2 max-w-[72ch] text-base text-fg-muted">
            This page is a placeholder that shows the colour tokens in the current theme. Switch
            between System, Light and Dark to check both.
          </p>
        </section>

        <section aria-labelledby="surfaces" className="space-y-3">
          <h2 id="surfaces" className="text-xl font-semibold">
            Surfaces and text
          </h2>
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
            {surfaces.map(({ label, className }) => (
              <div
                key={label}
                className={`${className} rounded-lg border border-line-strong p-4`}
                data-testid={`surface-${label.toLowerCase()}`}
              >
                <p className="font-medium text-fg">{label}</p>
                <p className="text-fg-muted">Secondary text</p>
              </div>
            ))}
          </div>
        </section>

        <section aria-labelledby="brand" className="space-y-3">
          <h2 id="brand" className="text-xl font-semibold">
            Brand and buttons
          </h2>
          <div className="flex flex-wrap items-center gap-3">
            <Button>Primary</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="ghost">Ghost</Button>
            <Button variant="destructive">Destructive</Button>
            <Button variant="link">Link</Button>
          </div>
        </section>

        <section aria-labelledby="severity" className="space-y-3">
          <h2 id="severity" className="text-xl font-semibold">
            Severity
          </h2>
          <ul className="flex flex-wrap gap-3">
            {severities.map(({ label, Icon, chip }) => (
              <li
                key={label}
                className={`${chip} inline-flex items-center gap-2 rounded-sm px-2 py-1 text-xs font-medium`}
              >
                <Icon aria-hidden className="size-4" />
                {label}
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="models" className="space-y-3">
          <h2 id="models" className="text-xl font-semibold">
            Models
          </h2>
          <ul className="flex flex-wrap gap-4">
            {models.map(({ label, Icon, swatch }) => (
              <li key={label} className="inline-flex items-center gap-2">
                <span aria-hidden className={`${swatch} size-2 rounded-sm`} />
                <Icon aria-hidden className="size-4 text-fg-muted" />
                <span>{label}</span>
              </li>
            ))}
          </ul>
        </section>

        <section aria-labelledby="risk" className="space-y-3">
          <h2 id="risk" className="text-xl font-semibold">
            Risk ramp
          </h2>
          <div className="flex max-w-md gap-0.5" role="img" aria-label="Risk ramp, low to high">
            {riskRamp.map((className) => (
              <span key={className} className={`${className} h-6 flex-1`} />
            ))}
          </div>
        </section>
      </main>
    </>
  );
}
