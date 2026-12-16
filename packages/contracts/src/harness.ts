// Contract-test harness: validates a response body against gateway.yaml or ml.yaml (API_CONTRACTS §9).
// Used by the Gateway's test-mode response validator, the ML consumer tests and this package's tests.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { Ajv2020, type ValidateFunction } from "ajv/dist/2020.js";
import addFormatsModule from "ajv-formats";
import { parse } from "yaml";

export type ContractName = "gateway" | "ml";
export type HttpMethod = "get" | "post" | "put" | "patch" | "delete";

export interface ResponseCheck {
  contract: ContractName;
  method: HttpMethod;
  /** OpenAPI path template, e.g. "/v1/analyze" or "/scans/{scanId}". */
  path: string;
  status: number | "default";
  body: unknown;
  mediaType?: string;
}

export interface ValidationResult {
  valid: boolean;
  /** "<instancePath> <message>" per problem; empty when valid. */
  errors: string[];
}

export interface ResponseExample {
  contract: ContractName;
  /** JSON pointer of the example inside the contract, for readable test names. */
  pointer: string;
  /** JSON pointer of the schema the example must satisfy. */
  schemaPointer: string;
  example: unknown;
}

type Json = Record<string, unknown>;

const JSON_MEDIA = "application/json";
const METHODS: readonly HttpMethod[] = ["get", "post", "put", "patch", "delete"];
// ajv-formats is CommonJS: under NodeNext the default import is module.exports, whose `.default` is the plugin.
const addFormats = addFormatsModule.default;

const documents = new Map<ContractName, Json>();
const validators = new Map<ContractName, Ajv2020>();
const compiled = new Map<string, ValidateFunction>();

const contractId = (name: ContractName): string =>
  `https://contracts.codesentinel.invalid/${name}.yaml`;

/** Parsed OpenAPI document; cached per process. */
export function loadContract(name: ContractName): Json {
  let doc = documents.get(name);
  if (!doc) {
    const file = fileURLToPath(new URL(`../${name}.yaml`, import.meta.url));
    doc = parse(readFileSync(file, "utf8")) as Json;
    documents.set(name, doc);
  }
  return doc;
}

function validatorFor(name: ContractName): Ajv2020 {
  let ajv = validators.get(name);
  if (!ajv) {
    // strict: false because the OpenAPI document carries non-schema keywords (paths, info, example, discriminator).
    ajv = new Ajv2020({ strict: false, allErrors: true });
    addFormats(ajv);
    ajv.addSchema(loadContract(name), contractId(name));
    validators.set(name, ajv);
  }
  return ajv;
}

const escape = (segment: string): string => segment.replace(/~/g, "~0").replace(/\//g, "~1");

function resolvePointer(doc: Json, pointer: string): unknown {
  return pointer
    .split("/")
    .slice(1)
    .map((s) => s.replace(/~1/g, "/").replace(/~0/g, "~"))
    .reduce<unknown>((node, key) => (node as Json | undefined)?.[key], doc);
}

/** Follows a local $ref chain and returns the pointer of the final object. */
function deref(doc: Json, pointer: string): string {
  const node = resolvePointer(doc, pointer) as Json | undefined;
  const ref = node?.["$ref"];
  return typeof ref === "string" && ref.startsWith("#") ? deref(doc, ref.slice(1)) : pointer;
}

function responseSchemaPointer(check: ResponseCheck): string {
  const doc = loadContract(check.contract);
  const opPointer = `/paths/${escape(check.path)}/${check.method}`;
  if (!resolvePointer(doc, opPointer)) {
    throw new Error(`${check.contract}: no operation ${check.method.toUpperCase()} ${check.path}`);
  }
  const statusKey = String(check.status);
  const responses = resolvePointer(doc, `${opPointer}/responses`) as Json;
  const key = statusKey in responses ? statusKey : "default" in responses ? "default" : undefined;
  if (!key) {
    throw new Error(
      `${check.contract}: ${check.method.toUpperCase()} ${check.path} documents no ${statusKey} response`,
    );
  }
  const responsePointer = deref(doc, `${opPointer}/responses/${key}`);
  const schemaPointer = `${responsePointer}/content/${escape(check.mediaType ?? JSON_MEDIA)}/schema`;
  if (!resolvePointer(doc, schemaPointer)) {
    throw new Error(
      `${check.contract}: response ${key} of ${check.path} has no ${check.mediaType ?? JSON_MEDIA} schema`,
    );
  }
  return schemaPointer;
}

function compile(contract: ContractName, schemaPointer: string): ValidateFunction {
  const key = `${contract}#${schemaPointer}`;
  let validate = compiled.get(key);
  if (!validate) {
    validate = validatorFor(contract).compile({ $ref: `${contractId(contract)}#${schemaPointer}` });
    compiled.set(key, validate);
  }
  return validate;
}

function result(validate: ValidateFunction, body: unknown): ValidationResult {
  const valid = validate(body);
  const errors = (validate.errors ?? []).map(
    (e) => `${e.instancePath || "/"} ${e.message ?? "is invalid"}`,
  );
  return { valid, errors };
}

/** Validates a response body against the contract; throws if the operation or status is not documented. */
export function validateResponse(check: ResponseCheck): ValidationResult {
  return result(compile(check.contract, responseSchemaPointer(check)), check.body);
}

/** Validates a value against a named component schema, e.g. ("ml", "AnalyzeRequest"). */
export function validateSchema(
  contract: ContractName,
  schemaName: string,
  value: unknown,
): ValidationResult {
  const pointer = `/components/schemas/${escape(schemaName)}`;
  if (!resolvePointer(loadContract(contract), pointer)) {
    throw new Error(`${contract}: no schema ${schemaName}`);
  }
  return result(compile(contract, pointer), value);
}

/** Validates a documented example (from responseExamples) against its schema. */
export function validateExample(item: ResponseExample): ValidationResult {
  return result(compile(item.contract, item.schemaPointer), item.example);
}

/** Every JSON response example in a contract, in path order, then component responses. */
export function responseExamples(contract: ContractName): ResponseExample[] {
  const doc = loadContract(contract);
  const out: ResponseExample[] = [];
  const collect = (responsePointer: string): void => {
    const pointer = `${responsePointer}/content/${escape(JSON_MEDIA)}`;
    const media = resolvePointer(doc, pointer) as Json | undefined;
    if (media && "example" in media) {
      out.push({
        contract,
        pointer: `${pointer}/example`,
        schemaPointer: `${pointer}/schema`,
        example: media["example"],
      });
    }
  };
  for (const [path, item] of Object.entries((doc["paths"] ?? {}) as Json)) {
    for (const method of METHODS) {
      const op = (item as Json)[method] as Json | undefined;
      for (const status of Object.keys((op?.["responses"] ?? {}) as Json)) {
        const pointer = `/paths/${escape(path)}/${method}/responses/${status}`;
        if (deref(doc, pointer) === pointer) collect(pointer);
      }
    }
  }
  const components = ((doc["components"] as Json | undefined)?.["responses"] ?? {}) as Json;
  for (const name of Object.keys(components)) collect(`/components/responses/${escape(name)}`);
  return out;
}
