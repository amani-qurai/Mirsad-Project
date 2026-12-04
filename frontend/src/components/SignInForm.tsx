"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { apiSend } from "../api/client";
import type { ApiError, User } from "../api/types";
import { useRouter } from "../i18n/navigation";
import { ErrorMessage } from "./ErrorMessage";

export function SignInForm() {
  const t = useTranslations("signIn");
  const router = useRouter();
  const [error, setError] = useState<ApiError | null>(null);
  const [working, setWorking] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setWorking(true);
    setError(null);
    const result = await apiSend<User>("POST", "/auth/login", {
      username: String(form.get("username") ?? ""),
      password: String(form.get("password") ?? ""),
    });
    setWorking(false);
    if (!result.ok) {
      setError(result.error);
      return;
    }
    router.replace("/");
    router.refresh();
  }

  return (
    <form className="card form" onSubmit={submit}>
      <label className="field">
        <span>{t("username")}</span>
        <input name="username" autoComplete="username" dir="ltr" required autoFocus />
      </label>
      <label className="field">
        <span>{t("password")}</span>
        <input name="password" type="password" autoComplete="current-password" dir="ltr" required />
      </label>
      <ErrorMessage error={error} />
      <button type="submit" className="button" disabled={working}>
        {working ? t("working") : t("submit")}
      </button>
    </form>
  );
}
