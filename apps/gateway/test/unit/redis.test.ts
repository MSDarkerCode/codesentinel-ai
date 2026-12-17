// ERROR_HANDLING §4.1, REDIS_DESIGN §9: which Redis errors mean "unavailable".
import { describe, expect, it } from "vitest";
import { isRedisUnreachable } from "../../src/data/redis.ts";
import { normalize } from "../../src/http/middleware/error.ts";

const named = (name: string, message: string, code?: string) =>
  Object.assign(new Error(message), { name, ...(code ? { code } : {}) });

describe("T-DB-002 isRedisUnreachable", () => {
  it.each([
    [
      "no retries left",
      named("MaxRetriesPerRequestError", "Reached the max retries per request limit"),
    ],
    ["connection closed", new Error("Connection is closed.")],
    [
      "offline queue off",
      new Error("Stream isn't writeable and enableOfflineQueue options is false"),
    ],
    ["2 s command timeout", new Error("Command timed out")],
    ["refused", named("Error", "connect ECONNREFUSED 127.0.0.1:6379", "ECONNREFUSED")],
    ["DNS", named("Error", "getaddrinfo EAI_AGAIN cache.example", "EAI_AGAIN")],
    [
      "instance full (OOM)",
      named("ReplyError", "OOM command not allowed when used memory > 'maxmemory'."),
    ],
  ])("%s is unavailable and becomes DEPENDENCY_UNAVAILABLE", (_name, err) => {
    expect(isRedisUnreachable(err)).toBe(true);
    expect(normalize(err).code).toBe("DEPENDENCY_UNAVAILABLE");
  });

  it.each([
    [
      "a wrong-type command",
      named("ReplyError", "WRONGTYPE Operation against a key holding the wrong kind of value"),
    ],
    ["a programming error", new TypeError("x is not a function")],
    ["a non-error", "Connection is closed."],
  ])("%s is not", (_name, err) => {
    expect(isRedisUnreachable(err)).toBe(false);
    expect(normalize(err).code).toBe("INTERNAL");
  });
});
