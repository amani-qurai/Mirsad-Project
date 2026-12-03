import { getTranslations } from "next-intl/server";
import { DEFAULT_LOCALE, HTML_LANG, dirFor } from "../src/locale";
import { routing } from "../src/i18n/routing";
import "./globals.css";

// Outside any locale (the middleware normally adds one): the default locale's page.
export default async function RootNotFound() {
  const t = await getTranslations({ locale: routing.defaultLocale, namespace: "notFound" });
  return (
    <html lang={HTML_LANG[DEFAULT_LOCALE]} dir={dirFor(DEFAULT_LOCALE)}>
      <body>
        <main className="page">
          <h1>{t("title")}</h1>
          <p>{t("body")}</p>
          <a href="/">{t("home")}</a>
        </main>
      </body>
    </html>
  );
}
