// Reading the API while a page is drawn on the server. The browser's cookie is passed
// on, so the API sees the same person the browser is signed in as.

import { cookies } from "next/headers";
import { getLocale } from "next-intl/server";
import { redirect } from "../i18n/navigation";
import { apiUrl } from "./config";
import { UNREACHABLE, readResult, type Result, type User } from "./types";

export async function apiGet<T>(path: string): Promise<Result<T>> {
  const cookie = (await cookies()).toString();
  try {
    const response = await fetch(`${apiUrl()}${path}`, {
      headers: cookie ? { cookie } : {},
      cache: "no-store",
    });
    return await readResult<T>(response);
  } catch {
    return { ok: false, status: 502, error: UNREACHABLE };
  }
}

/** Who is signed in, or null. */
export async function currentUser(): Promise<User | null> {
  const found = await apiGet<User>("/auth/me");
  return found.ok ? found.data : null;
}

/** The signed-in user; anyone else is sent to the sign-in page. */
export async function requireUser(): Promise<User> {
  const user = await currentUser();
  if (user === null) {
    redirect({ href: "/sign-in", locale: await getLocale() });
  }
  return user as User;
}
