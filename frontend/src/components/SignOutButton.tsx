"use client";

import { useTranslations } from "next-intl";
import { apiSend } from "../api/client";
import { useRouter } from "../i18n/navigation";

export function SignOutButton() {
  const t = useTranslations("account");
  const router = useRouter();

  async function signOut() {
    await apiSend("POST", "/auth/logout");
    router.replace("/sign-in");
    router.refresh();
  }

  return (
    <button type="button" className="link-button" onClick={signOut}>
      {t("signOut")}
    </button>
  );
}
