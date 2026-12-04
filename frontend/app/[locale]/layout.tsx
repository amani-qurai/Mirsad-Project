import type { Metadata } from "next";
import type { ReactNode } from "react";
import { hasLocale, NextIntlClientProvider } from "next-intl";
import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { currentUser } from "../../src/api/server";
import { LocaleSwitch } from "../../src/components/LocaleSwitch";
import { SignOutButton } from "../../src/components/SignOutButton";
import { Link } from "../../src/i18n/navigation";
import { routing } from "../../src/i18n/routing";
import { HTML_LANG, dirFor, localeOf } from "../../src/locale";
import "../globals.css";

type Props = { children: ReactNode; params: Promise<{ locale: string }> };

export function generateStaticParams() {
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({ params }: Omit<Props, "children">): Promise<Metadata> {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) return {};
  const t = await getTranslations({ locale, namespace: "app" });
  return { title: t("name"), description: t("description") };
}

// lang and dir are set here, on the document root, and nowhere else (NN-3).
export default async function LocaleLayout({ children, params }: Props) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const app = localeOf(locale);
  const t = await getTranslations("app");
  const account = await getTranslations("account");
  const nav = await getTranslations("nav");
  const user = await currentUser();
  return (
    <html lang={HTML_LANG[app]} dir={dirFor(app)}>
      <body>
        <NextIntlClientProvider>
          <header className="topbar">
            <Link href="/" className="brand">
              {t("name")}
            </Link>
            {user && (
              <nav className="nav" aria-label={nav("label")}>
                {user.role === "resolver" && <Link href="/upload">{nav("upload")}</Link>}
              </nav>
            )}
            <div className="topbar-end">
              {user && (
                <span className="who">
                  <bdi>{user.display_name}</bdi>
                  <span className="muted"> · {account(`roles.${user.role}`)}</span>
                </span>
              )}
              {user && <SignOutButton />}
              <LocaleSwitch />
            </div>
          </header>
          {children}
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
