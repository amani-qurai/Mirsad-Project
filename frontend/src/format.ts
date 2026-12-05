// The only place numbers, money and dates become text (NN-4).
//
// Every call site uses these helpers rather than building Intl objects itself: the
// options stay consistent, and construction is cached. Amounts may arrive as decimal
// strings (the API sends Decimal values as strings), which Intl formats exactly,
// without a detour through floating point.

import { INTL_TAG, MARKET, type Locale } from "./locale";

type Amount = number | string;

const cache = new Map<string, Intl.NumberFormat | Intl.DateTimeFormat | Intl.ListFormat>();

function numberFormat(locale: Locale, options: Intl.NumberFormatOptions): Intl.NumberFormat {
  const key = `n|${locale}|${JSON.stringify(options)}`;
  let formatter = cache.get(key) as Intl.NumberFormat | undefined;
  if (!formatter) {
    formatter = new Intl.NumberFormat(INTL_TAG[locale], { numberingSystem: "latn", ...options });
    cache.set(key, formatter);
  }
  return formatter;
}

function dateFormat(locale: Locale, options: Intl.DateTimeFormatOptions): Intl.DateTimeFormat {
  const key = `d|${locale}|${JSON.stringify(options)}`;
  let formatter = cache.get(key) as Intl.DateTimeFormat | undefined;
  if (!formatter) {
    formatter = new Intl.DateTimeFormat(INTL_TAG[locale], {
      numberingSystem: "latn",
      timeZone: MARKET.timeZone,
      ...options,
    });
    cache.set(key, formatter);
  }
  return formatter;
}

// Intl accepts decimal strings at runtime (ES2023); the bundled lib types lag behind.
type DecimalFormat = (value: Amount) => string;

export function formatCurrency(locale: Locale, value: Amount): string {
  return (numberFormat(locale, { style: "currency", currency: MARKET.currency }).format as DecimalFormat)(value);
}

/** Money as an axis tick: ₪250K, «‏250 ألف ₪». Never for a figure a person reads as the amount. */
// `minimumFractionDigits: 0`: without it Node 22 (CI and the image) keeps the shekel's two
// decimals as a floor and writes «₪250.0K» where Node 26 writes «₪250K» (D-045).
export function formatCompactCurrency(locale: Locale, value: Amount): string {
  return (numberFormat(locale, { style: "currency", currency: MARKET.currency, notation: "compact", minimumFractionDigits: 0, maximumFractionDigits: 1 })
    .format as DecimalFormat)(value);
}

export function formatNumber(locale: Locale, value: Amount): string {
  return (numberFormat(locale, {}).format as DecimalFormat)(value);
}

/** `value` is a fraction: 0.16 → 16%. */
export function formatPercent(locale: Locale, value: Amount): string {
  return (numberFormat(locale, { style: "percent", maximumFractionDigits: 2 }).format as DecimalFormat)(value);
}

/** A calendar date in the client's timezone. `value` is a Date or an ISO string. */
export function formatDate(locale: Locale, value: Date | string): string {
  return dateFormat(locale, { dateStyle: "medium" }).format(new Date(value));
}

/** A day, short, for a chart's axis: «7 نوفمبر», "Nov 7". No year, and no direction marks,
 * which an axis drawn left to right would scatter. */
export function formatShortDate(locale: Locale, value: Date | string): string {
  return dateFormat(locale, { day: "numeric", month: "short" }).format(new Date(value)).replace(/[\u200e\u200f\u061c]/g, "");
}

/** A list of names joined the way the language joins them («أ وب وج», "a, b and c"). */
export function formatList(locale: Locale, items: string[]): string {
  const key = `l|${locale}`;
  let formatter = cache.get(key) as Intl.ListFormat | undefined;
  if (!formatter) {
    formatter = new Intl.ListFormat(INTL_TAG[locale], { style: "long", type: "conjunction" });
    cache.set(key, formatter);
  }
  return formatter.format(items);
}

/** The same list as parts, so each name can be isolated (<bdi>): Arabic branch names in an
 * English sentence otherwise reorder the commas around them. */
export function formatListParts(locale: Locale, items: string[]): { type: "element" | "literal"; value: string }[] {
  formatList(locale, []); // builds and caches the formatter
  return (cache.get(`l|${locale}`) as Intl.ListFormat).formatToParts(items);
}
