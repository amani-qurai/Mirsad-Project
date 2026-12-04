import { getTranslations, setRequestLocale } from "next-intl/server";
import { currentUser } from "../../../src/api/server";
import { SignInForm } from "../../../src/components/SignInForm";
import { redirect } from "../../../src/i18n/navigation";

export default async function SignIn({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  if (await currentUser()) redirect({ href: "/", locale });
  const t = await getTranslations("signIn");
  const app = await getTranslations("app");
  return (
    <main className="sign-in">
      <div className="card">
        <div className="sign-in-head">
          <span className="brand-mark" aria-hidden="true" />
          <h1>{t("title")}</h1>
          <p>{app("description")}</p>
        </div>
        <SignInForm />
      </div>
    </main>
  );
}
