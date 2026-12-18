// @vitest-environment node
import { describe, expect, it } from "vitest";
import { GatewayConfigError, loadGatewayConfig } from "../lib/gateway-env";

const base = { APP_ENV: "local", PUBLIC_WEB_URL: "http://localhost:3000/" };

describe("gateway env (ENVIRONMENT_CONFIGURATION §4)", () => {
  it("defaults GATEWAY_URL to localhost:8080 locally and returns origins only", () => {
    expect(loadGatewayConfig(base)).toEqual({
      gatewayOrigin: "http://localhost:8080",
      webOrigin: "http://localhost:3000",
    });
  });

  it("uses GATEWAY_URL when set", () => {
    expect(loadGatewayConfig({ ...base, GATEWAY_URL: "http://gateway:8080" }).gatewayOrigin).toBe(
      "http://gateway:8080",
    );
  });

  it.each([
    ["http://localhost:8080/api", "GATEWAY_URL: origin_only"],
    ["http://localhost:8080/?x=1", "GATEWAY_URL: origin_only"],
    ["http://user:pw@localhost:8080", "GATEWAY_URL: origin_only"],
    ["ftp://localhost", "GATEWAY_URL"],
  ])("refuses GATEWAY_URL %s", (value, issue) => {
    expect(() => loadGatewayConfig({ ...base, GATEWAY_URL: value })).toThrow(issue);
  });

  it("requires an https GATEWAY_URL once deployed", () => {
    const deployed = { APP_ENV: "prod", PUBLIC_WEB_URL: "https://app.example.com" };
    expect(() => loadGatewayConfig(deployed)).toThrow("GATEWAY_URL: required");
    expect(() => loadGatewayConfig({ ...deployed, GATEWAY_URL: "http://api.example.com" })).toThrow(
      "GATEWAY_URL: https_required",
    );
    expect(
      loadGatewayConfig({ ...deployed, GATEWAY_URL: "https://api.example.com" }).gatewayOrigin,
    ).toBe("https://api.example.com");
  });

  it("names the failing variables without echoing values", () => {
    try {
      loadGatewayConfig({ ...base, GATEWAY_URL: "http://user:hunter2@localhost:8080" });
      expect.unreachable();
    } catch (error) {
      expect(error).toBeInstanceOf(GatewayConfigError);
      expect((error as Error).message).not.toContain("hunter2");
    }
  });
});
