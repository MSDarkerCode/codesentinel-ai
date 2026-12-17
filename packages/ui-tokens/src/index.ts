/**
 * Token names that exist in `tokens.css`. The unit test keeps both lists in step, so a token
 * cannot be added to one and forgotten in the other.
 */

export const themes = ["light", "dark"] as const;
export type Theme = (typeof themes)[number];

export const severities = ["critical", "high", "medium", "low"] as const;
export type Severity = (typeof severities)[number];

export const models = ["codebert", "xgboost", "gboost"] as const;
export type Model = (typeof models)[number];

/** Tokens whose value differs between light and dark. */
export const themedTokens = [
  "--bg-page",
  "--bg-surface",
  "--bg-raised",
  "--bg-subtle",
  "--text-primary",
  "--text-secondary",
  "--text-disabled",
  "--border-hairline",
  "--border-strong",
  "--border-input",
  "--brand",
  "--brand-hover",
  "--on-brand",
  "--brand-tint",
  "--focus-ring",
  "--danger-fill",
  "--sev-critical-text",
  "--sev-critical-tint",
  "--sev-high-text",
  "--sev-high-tint",
  "--sev-medium-text",
  "--sev-medium-tint",
  "--sev-low-text",
  "--sev-low-tint",
  "--sev-success-text",
  "--sev-success-tint",
  "--model-codebert",
  "--model-xgboost",
  "--model-gboost",
  "--metric",
  "--delta-mid",
  "--shadow-sm",
  "--shadow-md",
] as const;

/** Tokens that are the same in both themes. */
export const fixedTokens = [
  "--sev-critical",
  "--sev-high",
  "--sev-medium",
  "--sev-low",
  "--sev-success",
  "--risk-1",
  "--risk-2",
  "--risk-3",
  "--risk-4",
  "--risk-5",
  "--risk-6",
  "--risk-7",
  "--delta-good",
  "--delta-bad",
  "--radius-sm",
  "--radius-md",
  "--radius-lg",
  "--radius-xl",
  "--radius-full",
  "--space-0",
  "--space-1",
  "--space-2",
  "--space-3",
  "--space-4",
  "--space-5",
  "--space-6",
  "--space-8",
  "--space-10",
  "--space-12",
  "--space-16",
  "--z-base",
  "--z-sticky",
  "--z-dropdown",
  "--z-overlay",
  "--z-dialog",
  "--z-toast",
  "--z-palette",
  "--motion-fast",
  "--motion-base",
  "--motion-slow",
  "--ease-standard",
  "--font-sans",
  "--font-mono",
] as const;

export type TokenName = (typeof themedTokens)[number] | (typeof fixedTokens)[number];
