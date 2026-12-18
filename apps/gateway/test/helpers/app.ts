// Test app factory and log capture. Synthetic values only; fake secrets carry a "fake-" prefix.
import type { Express, Router } from "express";
import type { DestinationStream } from "pino";
import { createApp } from "../../src/app.ts";
import { LOCAL_SHA, type Config } from "../../src/config/env.ts";
import { DEFAULT_FLAGS } from "../../src/config/flags.ts";
import { createLogger } from "../../src/lib/logger.ts";
import {
  readinessProbe,
  type ReadinessCheck,
  type ReadinessChecks,
} from "../../src/modules/health/readiness.ts";

export const WEB_ORIGIN = "http://localhost:3000";
export const BUILT_AT = "2027-01-20T09:00:00.000Z";

export function makeConfig(overrides: Partial<Config> = {}): Config {
  return {
    appEnv: "test",
    port: 0,
    logLevel: "debug",
    trustProxyHops: 1,
    publicWebOrigin: WEB_ORIGIN,
    auth: {
      issuer: WEB_ORIGIN,
      audience: "codesentinel-gateway",
      jwksUrl: `${WEB_ORIGIN}/api/auth/jwks`,
    },
    redis: { url: "redis://localhost:6379", keyEnv: undefined, connectTimeoutMs: undefined },
    mongo: {
      uri: "mongodb://localhost:27017",
      dbName: "codesentinel_test",
      serverSelectionTimeoutMs: undefined,
    },
    build: { sha: LOCAL_SHA, builtAt: BUILT_AT },
    flags: { ...DEFAULT_FLAGS },
    limits: {
      snippetMaxLines: 2000,
      snippetMaxBytes: 204_800,
      uploadMaxFiles: 50,
      uploadMaxZipBytes: 10_485_760,
    },
    ...overrides,
  };
}

export type LogLine = Record<string, unknown> & { msg: string; level: string };

/** Collects the JSON lines pino writes. */
export class LogCapture implements DestinationStream {
  readonly lines: LogLine[] = [];
  private raw = "";

  write(chunk: string): void {
    this.raw += chunk;
    for (const line of chunk.split("\n")) {
      if (line.trim()) this.lines.push(JSON.parse(line) as LogLine);
    }
  }

  get text(): string {
    return this.raw;
  }

  named(msg: string): LogLine[] {
    return this.lines.filter((line) => line.msg === msg);
  }
}

export const okCheck: ReadinessCheck = { timeoutMs: 1000, ping: async () => undefined };
export const downCheck: ReadinessCheck = {
  timeoutMs: 1000,
  ping: async () => {
    throw new Error("connection refused");
  },
};
export const allOk: ReadinessChecks = { mongo: okCheck, redis: okCheck, ml: okCheck };

type MakeApp = {
  config?: Partial<Config>;
  readinessChecks?: ReadinessChecks;
  modelSet?: string | null;
  v1Routers?: Router[];
};

export function makeApp(options: MakeApp = {}): { app: Express; logs: LogCapture } {
  const logs = new LogCapture();
  const config = makeConfig(options.config);
  const app = createApp(
    {
      config,
      logger: createLogger(config, logs),
      // No result cache in tests: every request sees the checks configured for it.
      readiness: readinessProbe(options.readinessChecks ?? allOk, Date.now, 0),
      modelSet: () => options.modelSet ?? null,
    },
    options.v1Routers,
  );
  return { app, logs };
}
