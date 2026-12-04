// A finding's context holds values, never sentences (NN-6). Before a message is worded,
// each value is put in the reader's form: a branch code becomes the branch's name, a
// rate a percentage, an amount shekels, a date the Hebron calendar day (NN-4).

import { formatCurrency, formatDate, formatPercent } from "./format";
import type { Locale } from "./locale";

type Context = Record<string, string | number>;

const BRANCHES = new Set(["branch", "from_name", "chosen"]);
const RATES = new Set(["rate", "suggested_rate"]);
const AMOUNTS = new Set(["total"]);
const DATES = new Set(["date", "period_start", "period_end", "start", "end", "week"]);
const ISO_DATE = /^\d{4}-\d{2}-\d{2}/;

export function wordContext(context: Context, locale: Locale, branchNames: Map<string, string>): Context {
  const out: Context = {};
  for (const [key, value] of Object.entries(context)) {
    const text = String(value);
    if (BRANCHES.has(key)) out[key] = branchNames.get(text) ?? text;
    else if (RATES.has(key)) out[key] = formatPercent(locale, text);
    else if (AMOUNTS.has(key)) out[key] = formatCurrency(locale, text);
    else if (DATES.has(key) && ISO_DATE.test(text)) out[key] = formatDate(locale, text);
    else out[key] = value;
  }
  return out;
}
