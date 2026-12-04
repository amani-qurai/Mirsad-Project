// Calls from the browser, through the web server's /api proxy (D-032).

import { UNREACHABLE, readResult, type Result } from "./types";

export async function apiSend<T>(method: "POST" | "GET", path: string, body?: unknown): Promise<Result<T>> {
  const init: RequestInit = { method, credentials: "same-origin", cache: "no-store" };
  if (body instanceof FormData) {
    init.body = body; // the browser sets the multipart boundary itself
  } else if (body !== undefined) {
    init.body = JSON.stringify(body);
    init.headers = { "content-type": "application/json" };
  }
  try {
    return await readResult<T>(await fetch(`/api${path}`, init));
  } catch {
    return { ok: false, status: 0, error: UNREACHABLE };
  }
}
