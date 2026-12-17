// Readiness (FR-SYS-01, BACKEND_ARCHITECTURE §5.2, LOGGING_MONITORING §8). Each dependency task
// registers its check: Mongo (T-DB-001, ≤ 1 s), Redis (T-DB-002, ≤ 500 ms), ML (T-GW-004).
// A dependency without a registered check reports "down".
export const DEPENDENCIES = ["mongo", "redis", "ml"] as const;
export type Dependency = (typeof DEPENDENCIES)[number];
export type DependencyStatus = "ok" | "down";

export type ReadinessCheck = {
  timeoutMs: number;
  /** Resolves when the dependency answers; rejects (or exceeds timeoutMs) when it does not. */
  ping: (signal: AbortSignal) => Promise<void>;
};
export type ReadinessChecks = Partial<Record<Dependency, ReadinessCheck>>;
export type Readiness = { ready: boolean; status: Record<Dependency, DependencyStatus> };

/** ML down keeps the Gateway ready in degraded mode (rule-only analysis). */
const REQUIRED: readonly Dependency[] = ["mongo", "redis"];

async function probe(check: ReadinessCheck | undefined): Promise<DependencyStatus> {
  if (!check) return "down";
  const controller = new AbortController();
  let timer: NodeJS.Timeout | undefined;
  const timeout = new Promise<never>((_resolve, reject) => {
    timer = setTimeout(() => {
      controller.abort();
      reject(new Error("readiness check timed out"));
    }, check.timeoutMs);
  });
  try {
    await Promise.race([check.ping(controller.signal), timeout]);
    return "ok";
  } catch {
    return "down";
  } finally {
    clearTimeout(timer);
  }
}

/**
 * /readyz is public, so results are shared: concurrent calls wait for one in-flight check, and a
 * result is reused for READINESS_CACHE_MS. Slower-changing dependencies may cache longer inside
 * their own check (ML: 10 s, BACKEND_ARCHITECTURE §5.1).
 */
export const READINESS_CACHE_MS = 1_000;

export function readinessProbe(
  checks: ReadinessChecks,
  nowMs: () => number = Date.now,
  cacheMs: number = READINESS_CACHE_MS,
): () => Promise<Readiness> {
  let cached: { startedAt: number; result: Promise<Readiness> } | undefined;
  return () => {
    const now = nowMs();
    if (!cached || now - cached.startedAt >= cacheMs) {
      cached = { startedAt: now, result: checkReadiness(checks) };
    }
    return cached.result;
  };
}

export async function checkReadiness(checks: ReadinessChecks): Promise<Readiness> {
  const results = await Promise.all(DEPENDENCIES.map((name) => probe(checks[name])));
  const status = Object.fromEntries(DEPENDENCIES.map((name, i) => [name, results[i]])) as Record<
    Dependency,
    DependencyStatus
  >;
  return { ready: REQUIRED.every((name) => status[name] === "ok"), status };
}
