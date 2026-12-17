// Redis key builders (REDIS_DESIGN §3–§4, BACKEND_ARCHITECTURE L-5). Every Gateway key is built
// here, carries its TTL, and has validated segments; a lint rule forbids `cs:` literals elsewhere.
// BullMQ (`bull:*`) and Better Auth (`ba:*`) own their own key spaces and are not built here.
import { DAY, rateLimitTtl, TTL } from "./ttl.ts";

export type KeyKind = "string" | "hash" | "set" | "list" | "zset" | "counter" | "channel";

export type RedisKey = Readonly<{
  name: string;
  kind: KeyKind;
  /** Seconds. `null` only for the bounded denylist and for pub/sub channels. */
  ttlSeconds: number | null;
}>;

/** Opaque IDs, hex digests, versions and days: no `:`, so a value can never add a key segment. */
const SEGMENT = /^[A-Za-z0-9_.-]{1,128}$/;
const KEY_ENV = /^[a-z0-9-]{1,16}$/;

/** The message names the field, never the value: it may be client-supplied. */
function seg(value: string | number, field: string): string {
  const text = String(value);
  if (!SEGMENT.test(text)) throw new TypeError(`Invalid ${field} for a Redis key`);
  return text;
}

export type RateLimitSubject = { userId: string } | { ipHash: string };
export type StreamTokenPurpose = "stream" | "upload";

/**
 * `keyEnv` (REDIS_KEY_ENV) adds an environment segment when environments share one instance, so a
 * mis-pointed URL cannot collide silently (ENVIRONMENT_CONFIGURATION ENV-3).
 */
export function createKeys(keyEnv?: string) {
  if (keyEnv !== undefined && !KEY_ENV.test(keyEnv)) throw new TypeError("Invalid REDIS_KEY_ENV");
  const P = keyEnv ? `cs:${keyEnv}:` : "cs:";
  const key = (name: string, kind: KeyKind, ttlSeconds: number | null): RedisKey =>
    Object.freeze({ name: `${P}${name}`, kind, ttlSeconds });

  return {
    // R-1 cache (§4.1)
    analysis: (hash: string, lang: string, modelSet: string) =>
      key(
        `cache:an:${seg(hash, "hash")}:${seg(lang, "lang")}:${seg(modelSet, "modelSet")}`,
        "string",
        TTL.analysis,
      ),
    explanation: (unitHash: string, model: string, ver: string) =>
      key(
        `cache:ex:${seg(unitHash, "unitHash")}:${seg(model, "model")}:${seg(ver, "ver")}`,
        "string",
        TTL.explanation,
      ),
    modelSet: () => key("ml:modelset", "string", TTL.modelSet),
    dashboard: (userId: string, range: string) =>
      key(`dash:${seg(userId, "userId")}:${seg(range, "range")}`, "string", TTL.dashboard),
    aiResponse: (hash: string) => key(`ai:resp:${seg(hash, "hash")}`, "string", TTL.aiResponse),
    aiResponsesByScan: (scanId: string) =>
      key(`ai:resp:byScan:${seg(scanId, "scanId")}`, "set", TTL.aiResponse),
    embedding: (model: string, dims: number, sha256: string) =>
      key(
        `emb:${seg(model, "model")}:${seg(dims, "dims")}:${seg(sha256, "sha256")}`,
        "string",
        TTL.embedding,
      ),
    retrieval: (kbVersion: string, hash: string) =>
      key(`ret:${seg(kbVersion, "kbVersion")}:${seg(hash, "hash")}`, "string", TTL.retrieval),

    // R-2 short-term user memory (§4.2)
    memPrefs: (userId: string) => key(`mem:${seg(userId, "userId")}:prefs`, "hash", TTL.userMemory),
    memSuppressed: (userId: string) =>
      key(`mem:${seg(userId, "userId")}:supp`, "set", TTL.userMemory),
    memRecent: (userId: string) =>
      key(`mem:${seg(userId, "userId")}:recent`, "list", TTL.recentScans),
    aiThread: (threadId: string) =>
      key(`ai:thread:${seg(threadId, "threadId")}`, "hash", TTL.aiThread),
    aiThreadMessages: (threadId: string) =>
      key(`ai:thread:${seg(threadId, "threadId")}:msgs`, "list", TTL.aiThread),
    aiThreads: (userId: string) => key(`ai:threads:${seg(userId, "userId")}`, "zset", TTL.aiThread),

    // R-3 transient data (§4.3)
    transientCode: (scanId: string) =>
      key(`code:${seg(scanId, "scanId")}`, "string", TTL.transientCode),
    upload: (uploadId: string) => key(`upload:${seg(uploadId, "uploadId")}`, "string", TTL.upload),

    // R-4 protection (§4.4)
    rateLimit: (subject: RateLimitSubject, route: string, windowMs: number) => {
      const who =
        "userId" in subject
          ? `u:${seg(subject.userId, "userId")}`
          : `ip:${seg(subject.ipHash, "ipHash")}`;
      return key(`rl:${who}:${seg(route, "route")}`, "zset", rateLimitTtl(windowMs));
    },
    quota: (userId: string, day: string) =>
      key(`quota:${seg(userId, "userId")}:${seg(day, "day")}`, "counter", TTL.quota),
    idempotency: (userId: string, idempotencyKey: string) =>
      key(
        `idem:${seg(userId, "userId")}:${seg(idempotencyKey, "idempotencyKey")}`,
        "string",
        TTL.idempotency,
      ),
    streamToken: (jti: string, purpose: StreamTokenPurpose) =>
      key(
        `st:${seg(jti, "jti")}`,
        "string",
        purpose === "stream" ? TTL.streamToken : TTL.uploadToken,
      ),
    /** The only key without a TTL: bounded by the number of users (§4.4). */
    denylist: () => key("auth:deny", "set", null),
    aiBudgetUser: (userId: string, day: string) =>
      key(`ai:budget:user:${seg(userId, "userId")}:${seg(day, "day")}`, "counter", TTL.aiBudget),
    aiBudgetGlobal: (month: string) =>
      key(`ai:budget:global:${seg(month, "month")}`, "counter", TTL.aiBudget),

    // R-5, R-6 async work and fan-out (§4.5)
    jobState: (jobId: string) => key(`job:${seg(jobId, "jobId")}:state`, "hash", TTL.jobState),
    /** A pub/sub channel holds no data, so it has no TTL. */
    jobEvents: (jobId: string) => key(`job:${seg(jobId, "jobId")}:ev`, "channel", null),
    jobSeq: (jobId: string) => key(`job:${seg(jobId, "jobId")}:seq`, "counter", TTL.jobState),
    jobCancel: (jobId: string) => key(`job:${seg(jobId, "jobId")}:cancel`, "string", TTL.jobCancel),
    jobsActive: (userId: string) => key(`jobs:active:${seg(userId, "userId")}`, "set", DAY),
  } as const;
}

export type Keys = ReturnType<typeof createKeys>;
