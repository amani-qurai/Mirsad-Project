// Locales, their market settings and their direction: configuration, never literals in
// components (CLAUDE.md). Currency, locale and timezone moved twice before the client
// confirmed them (SAR → AED → ILS), which is why they live here and nowhere else.

export const LOCALES = ["ar", "en"] as const;
export type Locale = (typeof LOCALES)[number];

// Rania works in Arabic, so the system opens in Arabic.
export const DEFAULT_LOCALE: Locale = "ar";

/**
 * The tag every number, currency value and date is formatted with — inside translated
 * sentences too, since next-intl formats ICU arguments with this tag.
 *
 * `-u-nu-latn` pins Western digits. Plain `ar-PS` renders Arabic-Indic digits (١٬٢٣٤),
 * and the client's files and reports use Western ones (D-024). The URL stays `/ar`.
 */
export const INTL_TAG = {
  ar: "ar-PS-u-nu-latn",
  en: "en-PS-u-nu-latn",
} as const satisfies Record<Locale, string>;
export type IntlTag = (typeof INTL_TAG)[Locale];

/** The `lang` attribute on <html>: language and region, without the digit setting. */
export const HTML_LANG = { ar: "ar-PS", en: "en-PS" } as const satisfies Record<Locale, string>;

/** Market settings the formatters read. One edit changes them everywhere. */
export const MARKET = {
  currency: "ILS",
  timeZone: "Asia/Hebron",
} as const;

const RTL: ReadonlySet<Locale> = new Set<Locale>(["ar"]);

export function dirFor(locale: Locale): "rtl" | "ltr" {
  return RTL.has(locale) ? "rtl" : "ltr";
}

export function isLocale(value: unknown): value is Locale {
  return typeof value === "string" && (LOCALES as readonly string[]).includes(value);
}

/** The app locale behind an Intl tag (`ar-PS-u-nu-latn` → `ar`). */
export function localeOf(tag: string): Locale {
  const found = LOCALES.find((locale) => INTL_TAG[locale] === tag);
  if (!found) {
    throw new Error(`Unknown locale tag: ${tag}`);
  }
  return found;
}

/**
 * The query of the page being read, kept when its language changes: the range chosen,
 * the part opened, the page of lines. Without it the other language opens on another
 * period, and the two directions show different figures (found in M-027's walkthrough).
 * A key given more than once stays a list.
 */
export function queryOf(params: Iterable<[string, string]>): Record<string, string | string[]> {
  const query: Record<string, string | string[]> = {};
  for (const [key, value] of params) {
    const held = query[key];
    query[key] = held === undefined ? value : Array.isArray(held) ? [...held, value] : [held, value];
  }
  return query;
}
