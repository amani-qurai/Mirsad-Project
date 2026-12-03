"use client";

import { useLocale, useTranslations } from "next-intl";
import { Link, usePathname } from "../i18n/navigation";
import { HTML_LANG, INTL_TAG, localeOf } from "../locale";

// Links to the same page in the other language. The label is written in that language
// («English» on the Arabic page, «العربية» on the English one), so it reads to the
// person who needs it. `lang` makes a screen reader pronounce it in that language, and
// the visible word stays the accessible name (no aria-label or title replacing it:
// WCAG 2.5.3, so "click English" works with voice control).
export function LocaleSwitch() {
  const t = useTranslations("locale");
  const pathname = usePathname();
  const target = localeOf(useLocale()) === "ar" ? "en" : "ar";
  return (
    <Link
      href={pathname}
      locale={INTL_TAG[target]}
      lang={HTML_LANG[target]}
      hrefLang={HTML_LANG[target]}
      className="locale-switch"
    >
      {t("switch")}
    </Link>
  );
}
