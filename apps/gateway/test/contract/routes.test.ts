// API-G-02 (API_SPECIFICATION §6): every registry route exists in gateway.yaml and vice versa,
// and the access class of each route agrees with the contract's `security`.
import { loadContract } from "contracts/harness";
import { describe, expect, it } from "vitest";
import { v1Routes } from "../../src/http/routes/v1/index.ts";
import type { Account } from "../../src/modules/account/me.ts";
import { makeConfig } from "../helpers/app.ts";

type Operation = { operationId?: string; security?: Record<string, unknown>[] };
type PathItem = Record<string, Operation | unknown> & { servers?: unknown };
const contract = loadContract("gateway") as { paths: Record<string, PathItem> };
const VERBS = ["get", "post", "put", "patch", "delete"] as const;

/** Operational probes override `servers` (they sit outside /api/v1) and are not registry routes. */
const contractRoutes = Object.entries(contract.paths)
  .filter(([, item]) => item.servers === undefined)
  .flatMap(([path, item]) =>
    VERBS.filter((verb) => item[verb] !== undefined).map((verb) => ({
      key: `${verb.toUpperCase()} ${path}`,
      op: item[verb] as Operation,
    })),
  );

const stubAccount: Account = {
  getMe: async () => {
    throw new Error("not used");
  },
};
const defs = v1Routes({ account: stubAccount, config: makeConfig() });
const registryKey = (def: (typeof defs)[number]) =>
  `${def.method} ${def.path.replaceAll(/:(\w+)/g, "{$1}")}`;

describe("API-G-02 registry and gateway.yaml list the same routes", () => {
  it("every registry route is in the contract", () => {
    const inContract = new Set(contractRoutes.map((r) => r.key));
    expect(defs.map(registryKey).filter((key) => !inContract.has(key))).toEqual([]);
  });

  it("every contract route is in the registry", () => {
    const inRegistry = new Set(defs.map(registryKey));
    expect(contractRoutes.map((r) => r.key).filter((key) => !inRegistry.has(key))).toEqual([]);
  });

  it("a route open to guests has an empty security alternative; the others require the token", () => {
    for (const def of defs) {
      const op = contractRoutes.find((r) => r.key === registryKey(def))?.op;
      const security = op?.security ?? [{ bearerJwt: [] }];
      const allowsGuest = security.some((alternative) => Object.keys(alternative).length === 0);
      expect(allowsGuest, def.id).toBe(def.auth === "optionalUser");
    }
  });

  it("route IDs are unique", () => {
    expect(new Set(defs.map((d) => d.id)).size).toBe(defs.length);
  });
});
