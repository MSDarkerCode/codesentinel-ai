// Server-side configuration of the BFF and the server transport (ENVIRONMENT_CONFIGURATION §4).
// Pure function of the given environment, like auth-env.
import { z } from "zod";
import { APP_ENVS, type AppEnv } from "./auth-env";

const DEPLOYED_ENVS: ReadonlySet<AppEnv> = new Set(["preview", "staging", "prod"]);
/** Where `GATEWAY_URL` may be left unset: the compose and `pnpm dev` default. */
const LOCAL_GATEWAY_URL = "http://localhost:8080";

const EnvSchema = z
  .object({
    APP_ENV: z.enum(APP_ENVS).default("local"),
    PUBLIC_WEB_URL: z.url({ protocol: /^https?$/ }),
    GATEWAY_URL: z.url({ protocol: /^https?$/ }).optional(),
  })
  .superRefine((env, ctx) => {
    const issue = (path: string, message: string) =>
      ctx.addIssue({ code: "custom", path: [path], message });
    const deployed = DEPLOYED_ENVS.has(env.APP_ENV);

    if (!env.GATEWAY_URL) {
      if (deployed) issue("GATEWAY_URL", "required");
      return;
    }
    const url = new URL(env.GATEWAY_URL);
    // A base origin only: the BFF appends /api/v1 itself and must never be steered by a path or credentials.
    if (url.pathname !== "/" || url.search || url.hash || url.username || url.password)
      issue("GATEWAY_URL", "origin_only");
    if (deployed && url.protocol !== "https:") issue("GATEWAY_URL", "https_required");
  });

export type GatewayConfig = {
  /** Origin of GATEWAY_URL: the only host the BFF may call. */
  gatewayOrigin: string;
  /** Origin of PUBLIC_WEB_URL: the only accepted `Origin` of an unsafe BFF request. */
  webOrigin: string;
};

export class GatewayConfigError extends Error {
  readonly issues: readonly string[];
  constructor(issues: readonly string[]) {
    super(`Invalid gateway configuration: ${issues.join(", ")}`);
    this.name = "GatewayConfigError";
    this.issues = issues;
  }
}

export function loadGatewayConfig(
  source: Readonly<Record<string, string | undefined>>,
): GatewayConfig {
  const parsed = EnvSchema.safeParse(source);
  if (!parsed.success) {
    throw new GatewayConfigError(
      parsed.error.issues.map((i) => `${i.path.join(".") || "env"}: ${i.message}`),
    );
  }
  const env = parsed.data;
  return {
    gatewayOrigin: new URL(env.GATEWAY_URL ?? LOCAL_GATEWAY_URL).origin,
    webOrigin: new URL(env.PUBLIC_WEB_URL).origin,
  };
}
