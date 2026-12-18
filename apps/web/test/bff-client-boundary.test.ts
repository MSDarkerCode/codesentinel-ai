// @vitest-environment node
import path from "node:path";
import { describe, expect, it } from "vitest";
import { clientViolations, loadFiles } from "./support/client-boundary";

const root = path.resolve(import.meta.dirname, "..");

describe("FS-1 the Gateway JWT and server code never reach the client bundle", () => {
  it("no 'use client' file reaches auth, the BFF proxy, the server transport or a server package", () => {
    const files = loadFiles(root, ["app", "components", "lib"]);
    expect(files.size).toBeGreaterThan(10);
    expect(clientViolations(files)).toEqual([]);
  });

  it("lib/gateway.ts, the client's entry point, stays browser-safe", () => {
    const files = new Map([
      ...loadFiles(root, ["lib"]),
      [
        "components/probe.tsx",
        '"use client";\nimport { gateway } from "@/lib/gateway";\nexport const x = gateway;\n',
      ],
    ]);
    expect(clientViolations(files)).toEqual([]);
  });

  describe("the checker itself", () => {
    const withClient = (source: string, extra: Record<string, string> = {}) =>
      new Map([["components/c.tsx", `"use client";\n${source}`], ...Object.entries(extra)]);

    it.each([
      'import { mintGatewayToken } from "@/lib/auth-gateway-token";',
      'import { getAuth } from "../lib/auth";',
      'import { serverTransport } from "@/lib/gateway-server";',
      'import { createBffHandler } from "@/lib/bff/proxy";',
      'import { loadGatewayConfig } from "@/lib/gateway-env";',
      'import { SignJWT } from "jose";',
      'import fs from "node:fs";',
      'const m = import("@/lib/bff/server");',
      'export { getAuth } from "@/lib/auth";',
    ])("flags a direct import: %s", (line) => {
      expect(clientViolations(withClient(line))).toHaveLength(1);
    });

    it("flags a chain through a shared helper", () => {
      const files = withClient('import { x } from "@/lib/helper";', {
        "lib/helper.ts": 'import { getAuth } from "./auth";\nexport const x = getAuth;\n',
        "lib/auth.ts": "export const getAuth = 1;\n",
      });
      expect(clientViolations(files)).toEqual(["components/c.tsx -> lib/helper.ts -> lib/auth.ts"]);
    });

    it("ignores server files that no client file imports, and safe client imports", () => {
      const files = withClient('import { cn } from "@/lib/utils";', {
        "lib/utils.ts": "export const cn = 1;\n",
        "app/api/bff/route.ts": 'import { getBffHandler } from "@/lib/bff/server";\n',
      });
      expect(clientViolations(files)).toEqual([]);
    });
  });
});
