// Structured JSON logs (LOGGING_MONITORING §3): one object per line, camelCase fields, redaction.
import { createRequire } from "node:module";
import { pino, type DestinationStream, type Logger } from "pino";
import type { Config } from "../config/env.ts";

export type { Logger };

const SERVICE_NAME = "gateway-api";
export const REDACTED = "[REDACTED]";

/**
 * Never logged (LOGGING_MONITORING §3.4): code, bodies, tokens, cookies, secrets. Bodies, headers
 * and URLs are not passed to the logger at all; these paths are the second line of defence
 * (`*.headers` covers authorization, cookie and set-cookie). A top-level `code` is the error code
 * of `request_failed` lines and stays; nested `code` keys are redacted.
 */
const SENSITIVE = [
  ...["body", "content", "patch", "snippet", "source", "query", "headers", "st"],
  ...["url", "originalUrl", "email"],
];
const CREDENTIALS = [
  ...["authorization", "cookie", "token", "secret", "password", "apiKey", "jwt"],
  ...["accessToken", "refreshToken", "idToken"],
];
export const REDACT_PATHS = [
  "*.code",
  ...[...SENSITIVE, ...CREDENTIALS].flatMap((key) => [key, `*.${key}`]),
];

const require = createRequire(import.meta.url);
const packageVersion = (require("../../package.json") as { version: string }).version;

/** "0.0.0+4acebdd": package version plus the short git SHA of the build. */
export function serviceVersion(config: Config): string {
  return `${packageVersion}+${config.build.sha.slice(0, 7)}`;
}

export function createLogger(config: Config, destination?: DestinationStream): Logger {
  return pino(
    {
      level: config.logLevel,
      messageKey: "msg",
      errorKey: "err",
      base: { service: SERVICE_NAME, env: config.appEnv, version: serviceVersion(config) },
      timestamp: () => `,"ts":"${new Date().toISOString()}"`,
      formatters: { level: (label) => ({ level: label }) },
      redact: { paths: REDACT_PATHS, censor: REDACTED },
    },
    destination,
  );
}

/** Logger for failures before the configuration is known (for example invalid configuration). */
export function createBootLogger(destination?: DestinationStream): Logger {
  return pino(
    {
      messageKey: "msg",
      base: { service: SERVICE_NAME },
      timestamp: () => `,"ts":"${new Date().toISOString()}"`,
      formatters: { level: (label) => ({ level: label }) },
    },
    destination,
  );
}

/**
 * The error fields of a log line: type always, stack frames only for 5xx and fatal. The exception
 * message is left out because it can quote request data (a JSON parse error quotes the body).
 */
export function errorFields(err: unknown, withStack: boolean): { type: string; stack?: string } {
  const type = err instanceof Error ? err.name : typeof err;
  if (!withStack || !(err instanceof Error) || !err.stack) return { type };
  const frames = err.stack.split("\n").filter((line) => line.trimStart().startsWith("at "));
  return { type, stack: frames.join("\n") };
}
