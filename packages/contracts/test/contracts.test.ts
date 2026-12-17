// FR-SYS-02 (one error envelope), FR-SYS-06 (versioned paths), FR-SYS-07 (OpenAPI 3.x published) and
// example correctness for gateway.yaml and ml.yaml.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import {
  loadContract,
  requestExamples,
  responseExamples,
  validateExample,
  type ContractName,
} from "../src/harness.js";

type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any -- walking untyped OpenAPI YAML
const CONTRACTS: ContractName[] = ["gateway", "ml"];
const METHODS = ["get", "post", "put", "patch", "delete"];

const operations = (doc: Json) =>
  Object.entries(doc.paths as Json).flatMap(([path, item]) =>
    METHODS.filter((m) => item[m]).map((method) => ({
      path,
      item: item as Json,
      method,
      op: item[method] as Json,
    })),
  );

const resolveRef = (doc: Json, node: Json): Json =>
  typeof node.$ref === "string"
    ? resolveRef(
        doc,
        node.$ref
          .slice(2)
          .split("/")
          .reduce((n: Json, k: string) => n[k.replace(/~1/g, "/")], doc),
      )
    : node;

describe("FR-SYS-07: both services publish OpenAPI 3.1", () => {
  it.each(CONTRACTS)("%s.yaml declares openapi 3.1.x with paths", (name) => {
    const doc = loadContract(name);
    expect(doc.openapi).toMatch(/^3\.1\./);
    expect(Object.keys(doc.paths as Json).length).toBeGreaterThan(0);
  });
});

describe("FR-SYS-06: versioned public paths", () => {
  it("Gateway business paths sit under the /api/v1 server; only probes and /version override it", () => {
    const doc = loadContract("gateway");
    expect((doc.servers as Json[])[0]?.url).toMatch(/\/api\/v1$/);
    const overridden = Object.entries(doc.paths as Json)
      .filter(([, item]) => item.servers)
      .map(([p]) => p)
      .sort();
    expect(overridden).toEqual(["/healthz", "/readyz", "/version"]);
  });

  it("ML business paths start with /v1/", () => {
    const paths = Object.keys(loadContract("ml").paths as Json).filter(
      (p) => !["/healthz", "/readyz"].includes(p),
    );
    expect(paths.length).toBeGreaterThan(0);
    for (const p of paths) expect(p).toMatch(/^\/v1\//);
  });
});

describe("FR-SYS-02: one error envelope", () => {
  it.each(CONTRACTS)(
    "every %s 4xx/5xx JSON response uses ErrorEnvelope (probes excepted)",
    (name) => {
      const doc = loadContract(name);
      for (const { path, op } of operations(doc)) {
        if (["/healthz", "/readyz"].includes(path)) continue;
        for (const [status, response] of Object.entries(op.responses as Json)) {
          if (!/^[45]/.test(status)) continue;
          const schema = resolveRef(doc, response).content["application/json"].schema;
          expect(schema.$ref, `${name} ${path} ${status}`).toBe(
            "#/components/schemas/ErrorEnvelope",
          );
        }
      }
    },
  );

  it("Gateway ErrorCode equals the HTTP catalogue in ERROR_HANDLING §3.1–3.2", () => {
    const md = readFileSync(
      fileURLToPath(new URL("../../../docs/architecture/ERROR_HANDLING.md", import.meta.url)),
      "utf8",
    );
    const section = md.slice(md.indexOf("### 3.1"), md.indexOf("### 3.3"));
    const documented = [...section.matchAll(/^\| `([A-Z_]+)` \|/gm)].map((m) => m[1]).sort();
    const contract = [
      ...((loadContract("gateway").components as Json).schemas.ErrorCode.enum as string[]),
    ].sort();
    expect(documented.length).toBeGreaterThan(30);
    expect(contract).toEqual(documented);
  });

  it("ML error codes are a subset of the Gateway catalogue", () => {
    const gw = new Set(
      (loadContract("gateway").components as Json).schemas.ErrorCode.enum as string[],
    );
    for (const code of (loadContract("ml").components as Json).schemas.ErrorCode.enum as string[])
      expect(gw.has(code), code).toBe(true);
  });
});

/** Pointers of JSON bodies (inline responses, component responses, request bodies) that lack an example. */
const missingExamples = (doc: Json): string[] => {
  const json = (node: Json | undefined) => node?.content?.["application/json"] as Json | undefined;
  const missing: string[] = [];
  const check = (pointer: string, node: Json | undefined) => {
    const media = json(node);
    if (media && !("example" in media)) missing.push(pointer);
  };
  for (const { path, method, op } of operations(doc)) {
    const at = `/paths/${path}/${method}`;
    if (op.requestBody && !op.requestBody.$ref) check(`${at}/requestBody`, op.requestBody);
    for (const [status, response] of Object.entries(op.responses as Json))
      if (!response.$ref) check(`${at}/responses/${status}`, response);
  }
  for (const [name, response] of Object.entries((doc.components?.responses ?? {}) as Json))
    check(`/components/responses/${name}`, response);
  return missing;
};

describe("examples (API_CONTRACTS §10: an example for each response)", () => {
  for (const name of CONTRACTS) {
    it(`${name}.yaml has an example for every JSON response and request body`, () => {
      expect(missingExamples(loadContract(name))).toEqual([]);
    });
    const examples = [...responseExamples(name), ...requestExamples(name)];
    it.each(examples.map((e) => [e.pointer, e] as const))(
      `${name}: %s matches its schema`,
      (_p, e) => {
        expect(validateExample(e).errors).toEqual([]);
      },
    );
  }

  it("collects the ML /v1/analyze request example", () => {
    expect(requestExamples("ml").map((e) => e.pointer)).toContain(
      "/paths/~1v1~1analyze/post/requestBody/content/application~1json/example",
    );
  });
});
