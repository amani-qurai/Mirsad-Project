import { IntlMessageFormat } from "intl-messageformat";
import { describe, expect, it } from "vitest";
import ar from "../messages/ar.json";
import en from "../messages/en.json";
import { INTL_TAG, type Locale } from "./locale";

// intl-messageformat AST element types: 1 argument, 2 number, 3 date, 4 time, 5 select, 6 plural,
// 8 tag (a rich-text tag such as <iso>, which isolates a name's direction).
type Element = { type: number; value?: string; options?: Record<string, { value: Element[] }>; children?: Element[] };

function flatten(obj: object, prefix = ""): Record<string, string> {
  const out: Record<string, string> = {};
  for (const [key, value] of Object.entries(obj)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "string") out[path] = value;
    else Object.assign(out, flatten(value as object, path));
  }
  return out;
}

const CATALOGUES: Record<Locale, Record<string, string>> = { ar: flatten(ar), en: flatten(en) };
const ARABIC_INDIC = /[٠-٩۰-۹]/;
// Arabic has six plural categories. `zero` falls back to `other`, so it is optional;
// the other five must each have their own wording (the conventions skill, i18n-rtl.md).
const ARABIC_PLURALS = ["one", "two", "few", "many", "other"];

/** Sample values for every argument: numbers wherever a number fits. */
function samples(elements: Element[], values: Record<string, unknown> = {}): Record<string, unknown> {
  for (const el of elements) {
    if (el.type === 1 || el.type === 2 || el.type === 6) values[el.value!] = 1250;
    if (el.type === 3 || el.type === 4) values[el.value!] = new Date("2026-12-05T10:00:00Z");
    if (el.type === 5) values[el.value!] = Object.keys(el.options!)[0];
    if (el.type === 8) values[el.value!] = (chunks: unknown[]) => chunks.join("");
    for (const option of Object.values(el.options ?? {})) samples(option.value, values);
    if (el.children) samples(el.children, values);
  }
  return values;
}

function plurals(elements: Element[], found: Element[] = []): Element[] {
  for (const el of elements) {
    if (el.type === 6) found.push(el);
    for (const option of Object.values(el.options ?? {})) plurals(option.value, found);
  }
  return found;
}

describe.each(["ar", "en"] as const)("%s messages", (locale) => {
  it.each(Object.entries(CATALOGUES[locale]))("%s parses and renders with Western digits", (_key, message) => {
    const format = new IntlMessageFormat(message, INTL_TAG[locale]);
    const rendered = format.format(samples(format.getAst() as Element[]));
    const text = Array.isArray(rendered) ? rendered.join("") : String(rendered);
    expect(text).not.toMatch(ARABIC_INDIC);
  });
});

describe("Arabic plurals", () => {
  it.each(Object.entries(CATALOGUES.ar))("%s covers one, two, few, many and other", (_key, message) => {
    const format = new IntlMessageFormat(message, INTL_TAG.ar);
    for (const plural of plurals(format.getAst() as Element[])) {
      expect(Object.keys(plural.options!)).toEqual(expect.arrayContaining(ARABIC_PLURALS));
    }
  });

  it("puts the number inside the sentence in Western digits", () => {
    const format = new IntlMessageFormat(CATALOGUES.ar["errors.FILE_TABLE_AMBIGUOUS"], INTL_TAG.ar);
    expect(format.format({ file: "x.csv", count: 12 })).toContain("12 جدولًا");
  });
});
