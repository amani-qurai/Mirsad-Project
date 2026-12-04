// The browser talks to the API through the web server, at /api/… (D-032). One origin:
// the session cookie is first-party, there is no CORS to configure, and the API's port
// is never exposed to the browser.
//
// Only what the API needs is passed on: the cookie, the body and its type. Set-Cookie
// comes back untouched, so signing in and out work as the API decided them.

import { apiUrl } from "./config";
import { UNREACHABLE } from "./types";

const PASSED_IN = ["cookie", "content-type", "accept"];
const PASSED_OUT = ["content-type"];

export async function forward(request: Request, path: string[]): Promise<Response> {
  const incoming = new URL(request.url);
  const target = `${apiUrl()}/${path.map(encodeURIComponent).join("/")}${incoming.search}`;

  const headers = new Headers();
  for (const name of PASSED_IN) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  const hasBody = request.method !== "GET" && request.method !== "HEAD";

  let upstream: Response;
  try {
    upstream = await fetch(target, {
      method: request.method,
      headers,
      body: hasBody ? await request.arrayBuffer() : undefined,
      redirect: "manual",
      cache: "no-store",
    });
  } catch {
    return Response.json({ error: UNREACHABLE }, { status: 502 });
  }

  const out = new Headers();
  for (const name of PASSED_OUT) {
    const value = upstream.headers.get(name);
    if (value) out.set(name, value);
  }
  for (const cookie of upstream.headers.getSetCookie()) out.append("set-cookie", cookie);
  return new Response(upstream.body, { status: upstream.status, headers: out });
}
