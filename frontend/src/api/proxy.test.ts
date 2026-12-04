import { afterEach, describe, expect, it, vi } from "vitest";
import { forward } from "./proxy";
import { readResult } from "./types";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

function upstream(status: number, body: unknown, headers: Record<string, string> = {}, cookies: string[] = []) {
  const out = new Headers({ "content-type": "application/json", ...headers });
  for (const cookie of cookies) out.append("set-cookie", cookie);
  return new Response(JSON.stringify(body), { status, headers: out });
}

describe("the /api proxy (D-032)", () => {
  it("passes the path, query, cookie and body to the API", async () => {
    vi.stubEnv("API_URL", "http://api:8000/");
    const fetchMock = vi.fn(async () => upstream(200, { ok: true }));
    vi.stubGlobal("fetch", fetchMock);
    const request = new Request("http://web/api/reports/weeks/2026-11-01?x=1", {
      method: "POST",
      headers: { cookie: "mirsad_session=abc", "content-type": "application/json", "x-other": "dropped" },
      body: JSON.stringify({ a: 1 }),
    });

    await forward(request, ["reports", "weeks", "2026-11-01"]);

    const [url, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://api:8000/reports/weeks/2026-11-01?x=1");
    const headers = init.headers as Headers;
    expect(headers.get("cookie")).toBe("mirsad_session=abc");
    expect(headers.get("x-other")).toBeNull();
    expect(new TextDecoder().decode(init.body as ArrayBuffer)).toBe('{"a":1}');
  });

  it("hands back the API's status, body and Set-Cookie, so signing in works", async () => {
    vi.stubGlobal("fetch", async () =>
      upstream(200, { username: "rania" }, {}, ["mirsad_session=t; HttpOnly; Secure; SameSite=lax; Path=/"]),
    );
    const response = await forward(new Request("http://web/api/auth/login", { method: "POST", body: "{}" }), [
      "auth",
      "login",
    ]);
    expect(response.status).toBe(200);
    expect(response.headers.getSetCookie()).toEqual(["mirsad_session=t; HttpOnly; Secure; SameSite=lax; Path=/"]);
    expect(await response.json()).toEqual({ username: "rania" });
  });

  it("sends no body with a GET", async () => {
    const fetchMock = vi.fn(async () => upstream(200, {}));
    vi.stubGlobal("fetch", fetchMock);
    await forward(new Request("http://web/api/auth/me"), ["auth", "me"]);
    const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
    expect(init.body).toBeUndefined();
  });

  it("answers with a code, not a sentence, when the API cannot be reached (NN-6)", async () => {
    vi.stubGlobal("fetch", async () => {
      throw new TypeError("fetch failed");
    });
    const response = await forward(new Request("http://web/api/auth/me"), ["auth", "me"]);
    expect(response.status).toBe(502);
    expect(await response.json()).toEqual({ error: { code: "INTERNAL_ERROR", context: {} } });
  });

  it("keeps a path segment from reaching another route", async () => {
    const fetchMock = vi.fn(async () => upstream(200, {}));
    vi.stubGlobal("fetch", fetchMock);
    vi.stubEnv("API_URL", "http://api:8000");
    await forward(new Request("http://web/api/uploads/1%2F..%2Fx"), ["uploads", "1/../x"]);
    const [url] = fetchMock.mock.calls[0] as unknown as [string];
    expect(url).toBe("http://api:8000/uploads/1%2F..%2Fx");
  });
});

describe("reading an API answer", () => {
  it("returns the API's error code and context", async () => {
    const result = await readResult(upstream(401, { error: { code: "AUTH_INVALID", context: {} } }));
    expect(result).toEqual({ ok: false, status: 401, error: { code: "AUTH_INVALID", context: {} } });
  });

  it("treats an answer that is not the API's as INTERNAL_ERROR, never shows it", async () => {
    const html = new Response("<html>Bad gateway</html>", { status: 502 });
    expect(await readResult(html)).toEqual({ ok: false, status: 502, error: { code: "INTERNAL_ERROR", context: {} } });
  });
});
