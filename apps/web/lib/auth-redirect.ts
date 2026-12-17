// Return-to paths (FR-AUTH-04, AUTH-07): only a relative path on our own origin is ever followed.

export const DEFAULT_AFTER_SIGN_IN = "/dashboard";

/** Decodes up to a few layers so `%2F%2Fevil` and `%252F%252Fevil` cannot hide a second slash. */
function fullyDecode(value: string): string | undefined {
  let current = value;
  for (let i = 0; i < 4; i += 1) {
    let next: string;
    try {
      next = decodeURIComponent(current);
    } catch {
      return undefined;
    }
    if (next === current) return current;
    current = next;
  }
  return undefined;
}

/** True only for a same-origin absolute path such as `/history?page=2`. */
export function isSafeRelativePath(value: unknown): value is string {
  if (typeof value !== "string" || value.length === 0 || value.length > 2048) return false;
  const decoded = fullyDecode(value);
  if (decoded === undefined) return false;
  for (const candidate of [value, decoded]) {
    if (!candidate.startsWith("/")) return false;
    // `//host` and `/\host` are protocol-relative to browsers; control characters split headers.
    if (candidate.startsWith("//") || candidate.startsWith("/\\")) return false;
    // eslint-disable-next-line no-control-regex -- rejecting control characters is the point
    if (/[\u0000-\u001f\u007f\\]/.test(candidate)) return false;
  }
  return true;
}

/** The `next` parameter, or the default when it is missing or unsafe. */
export function safeNext(value: unknown, fallback: string = DEFAULT_AFTER_SIGN_IN): string {
  return isSafeRelativePath(value) ? value : fallback;
}
