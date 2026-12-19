// T-AUTH-006: the admin:grant command without databases (AUTHORIZATION_RULES AS-1, AS-3). The real
// MongoDB and Redis path is in test/integration/admin-grant.test.ts.
import { describe, expect, it, vi } from "vitest";
import type { Auth } from "../lib/auth";
import { runAdminGrant, setUserRole, type CliDeps } from "../lib/auth-admin-grant";

type FakeUser = { id: string; email: string; role?: string };

function fakeAuth(users: FakeUser[]) {
  const updateUser = vi.fn(async (id: string, data: { role: string }) => {
    const user = users.find((u) => u.id === id);
    if (user) user.role = data.role;
    return user;
  });
  const context = {
    internalAdapter: {
      findUserByEmail: async (email: string) => {
        const user = users.find((u) => u.email === email.toLowerCase());
        return user ? { user: { ...user }, accounts: [] } : null;
      },
      updateUser,
    },
    adapter: {
      count: async () => users.filter((u) => u.role === "admin").length,
    },
  };
  return { auth: { $context: Promise.resolve(context) } as unknown as Auth, updateUser };
}

function run(argv: string[], users: FakeUser[], options: { appEnv?: string } = {}) {
  const out: string[] = [];
  const err: string[] = [];
  const { auth, updateUser } = fakeAuth(users);
  const close = vi.fn(async () => undefined);
  const deps: CliDeps = {
    connect: async () => ({
      auth,
      appEnv: (options.appEnv ?? "local") as never,
      dbName: "codesentinel_local",
      close,
    }),
  };
  const io = { out: (l: string) => out.push(l), err: (l: string) => err.push(l) };
  return { done: runAdminGrant(argv, {}, io, deps), out, err, close, updateUser };
}

describe("AS-1 setUserRole", () => {
  it("grants and revokes by email, case-insensitively", async () => {
    const users = [
      { id: "1", email: "ada@example.com" },
      { id: "2", email: "bob@example.com", role: "admin" },
    ];
    const { auth } = fakeAuth(users);
    expect(await setUserRole(auth, "ADA@example.com", "admin")).toEqual({
      ok: true,
      change: "granted",
      role: "admin",
    });
    expect(users[0]?.role).toBe("admin");
    expect(await setUserRole(auth, "ada@example.com", "user")).toEqual({
      ok: true,
      change: "revoked",
      role: "user",
    });
  });

  it("refuses an unknown email and writes nothing", async () => {
    const { auth, updateUser } = fakeAuth([]);
    expect(await setUserRole(auth, "nobody@example.com", "admin")).toEqual({
      ok: false,
      reason: "USER_NOT_FOUND",
    });
    expect(updateUser).not.toHaveBeenCalled();
  });

  it("AS-3 refuses to revoke the last admin", async () => {
    const users = [{ id: "1", email: "ada@example.com", role: "admin" }];
    const { auth, updateUser } = fakeAuth(users);
    expect(await setUserRole(auth, "ada@example.com", "user")).toEqual({
      ok: false,
      reason: "LAST_ADMIN",
    });
    expect(updateUser).not.toHaveBeenCalled();
  });

  it("reports an unchanged role without writing, and treats unknown role values as user", async () => {
    const users = [{ id: "1", email: "ada@example.com", role: "Admin" }];
    const { auth, updateUser } = fakeAuth(users);
    expect(await setUserRole(auth, "ada@example.com", "user")).toEqual({
      ok: true,
      change: "unchanged",
      role: "user",
    });
    expect(updateUser).not.toHaveBeenCalled();
  });
});

describe("AS-1 admin:grant command", () => {
  it("grants with exit code 0 and names the environment and database it changed", async () => {
    const r = run(["--email", "ada@example.com"], [{ id: "1", email: "ada@example.com" }]);
    expect(await r.done).toBe(0);
    expect(r.out.join("\n")).toContain("Environment local, database codesentinel_local");
    expect(r.out.join("\n")).toContain("ada@example.com: role admin granted");
    expect(r.close).toHaveBeenCalledOnce();
  });

  it("revokes with --revoke", async () => {
    const users = [
      { id: "1", email: "ada@example.com", role: "admin" },
      { id: "2", email: "bob@example.com", role: "admin" },
    ];
    const r = run(["--email", "ada@example.com", "--revoke"], users);
    expect(await r.done).toBe(0);
    expect(users[0]?.role).toBe("user");
  });

  it("refuses an unknown email with exit code 1 and still closes the connections", async () => {
    const r = run(["--email", "nobody@example.com"], []);
    expect(await r.done).toBe(1);
    expect(r.err.join("\n")).toContain("must sign in once first");
    expect(r.close).toHaveBeenCalledOnce();
  });

  it.each([[[]], [["--email"]], [["--email", "not-an-email"]], [["--emial", "a@example.com"]]])(
    "rejects bad usage %j with exit code 2 before connecting",
    async (argv) => {
      const r = run(argv, []);
      expect(await r.done).toBe(2);
      expect(r.err.join("\n")).toContain("Usage:");
      expect(r.close).not.toHaveBeenCalled();
    },
  );

  it.each(["preview", "staging", "prod"])(
    "asks for --yes before writing when APP_ENV is %s",
    async (appEnv) => {
      const users: FakeUser[] = [{ id: "1", email: "ada@example.com" }];
      const refused = run(["--email", "ada@example.com"], users, { appEnv });
      expect(await refused.done).toBe(2);
      expect(refused.updateUser).not.toHaveBeenCalled();
      const confirmed = run(["--email", "ada@example.com", "--yes"], users, { appEnv });
      expect(await confirmed.done).toBe(0);
      expect(users[0]?.role).toBe("admin");
    },
  );
});

describe("AS-1 admin:grant never prints secrets", () => {
  const fakeSecret = "fake-secret-value-do-not-print-0123456789";
  const fakeUri = "mongodb://fake-user:fake-password@localhost:27017";

  it("reports a bad configuration by variable name, never by value", async () => {
    const out: string[] = [];
    const err: string[] = [];
    const code = await runAdminGrant(
      ["--email", "ada@example.com"],
      {
        PUBLIC_WEB_URL: "http://localhost:3000",
        BETTER_AUTH_SECRET: "fake-short",
        MONGODB_URI: `${fakeUri}/codesentinel`,
        REDIS_URL: "redis://:fake-redis-password@localhost:6379",
      },
      { out: (l) => out.push(l), err: (l) => err.push(l) },
    );
    expect(code).toBe(2);
    const printed = [...out, ...err].join("\n");
    expect(printed).toContain("BETTER_AUTH_SECRET");
    for (const value of ["fake-short", "fake-password", "fake-redis-password"])
      expect(printed).not.toContain(value);
  });

  it("reports a connection failure by error name only", async () => {
    const err: string[] = [];
    const code = await runAdminGrant(
      ["--email", "ada@example.com"],
      {},
      { out: () => undefined, err: (l) => err.push(l) },
      {
        connect: async () => {
          throw new Error(`connect failed for ${fakeUri} with ${fakeSecret}`);
        },
      },
    );
    expect(code).toBe(2);
    expect(err.join("\n")).toBe("Could not connect: Error");
  });
});
