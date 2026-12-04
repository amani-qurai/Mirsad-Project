// What the API sends back. Errors are a code and its context, never a sentence (NN-6);
// the interface words them from `errors.<CODE>` in the locale files.

export type ApiError = { code: string; context: Record<string, string | number> };

export type Result<T> = { ok: true; data: T } | { ok: false; status: number; error: ApiError };

export type Role = "resolver" | "owner";

export type User = { username: string; display_name: string; role: Role };

/** Anything the API answered that is not one of its own errors (it was down, a proxy
 * spoke instead) is reported as INTERNAL_ERROR: something failed on our side, nothing changed. */
export const UNREACHABLE: ApiError = { code: "INTERNAL_ERROR", context: {} };

export async function readResult<T>(response: Response): Promise<Result<T>> {
  let body: unknown = null;
  try {
    body = await response.json();
  } catch {
    body = null;
  }
  if (response.ok) return { ok: true, data: body as T };
  const error = (body as { error?: ApiError } | null)?.error;
  return { ok: false, status: response.status, error: error?.code ? error : UNREACHABLE };
}
