import { getTranslations, setRequestLocale } from "next-intl/server";
import { requireUser } from "../../src/api/server";

export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const user = await requireUser();
  const t = await getTranslations("home");
  return (
    <main className="page">
      <h1>{t("title")}</h1>
      <p>{t("welcome", { name: user.display_name })}</p>
    </main>
  );
}
