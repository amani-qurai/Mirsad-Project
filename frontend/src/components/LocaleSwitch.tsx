"use client";

import { useLocale, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { Suspense } from "react";
import { Link, usePathname } from "../i18n/navigation";
import { HTML_LANG, INTL_TAG, localeOf, queryOf } from "../locale";

// Links to the same page in the other language: the same path and the same query, so a
// range chosen in Arabic is the range shown in English (M-027). The label is written in
// that language («English» on the Arabic page, «العربية» on the English one), so it reads
// to the person who needs it. `lang` makes a screen reader pronounce it in that language,
// and the visible word stays the accessible name (no aria-label or title replacing it:
// WCAG 2.5.3, so "click English" works with voice control).
export function LocaleSwitch() {
  // Reading the query needs a boundary on pages rendered ahead of time; until it is
  // read, the link keeps the path alone.
  return (
    <Suspense fallback={<SwitchLink query={{}} />}>
      <WithQuery />
    </Suspense>
  );
}

function WithQuery() {
  const params = useSearchParams();
  return <SwitchLink query={queryOf(params.entries())} />;
}

function SwitchLink({ query }: { query: Record<string, string | string[]> }) {
  const t = useTranslations("locale");
  const pathname = usePathname();
  const target = localeOf(useLocale()) === "ar" ? "en" : "ar";
  return (
    <Link
      href={{ pathname, query }}
      locale={INTL_TAG[target]}
      lang={HTML_LANG[target]}
      hrefLang={HTML_LANG[target]}
      className="locale-switch"
    >
      {t("switch")}
    </Link>
  );
}
