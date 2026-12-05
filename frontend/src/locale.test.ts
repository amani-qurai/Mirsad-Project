import { describe, expect, it } from "vitest";
import { DEFAULT_LOCALE, HTML_LANG, INTL_TAG, LOCALES, MARKET, dirFor, isLocale, localeOf, queryOf } from "./locale";

describe("locale configuration", () => {
  it("is rtl for Arabic and ltr for English", () => {
    expect(dirFor("ar")).toBe("rtl");
    expect(dirFor("en")).toBe("ltr");
  });

  it("opens in a configured locale", () => {
    expect(LOCALES).toContain(DEFAULT_LOCALE);
  });

  it("formats for Palestine, in shekels, on Hebron time", () => {
    expect(MARKET.currency).toBe("ILS");
    expect(MARKET.timeZone).toBe("Asia/Hebron");
    expect(HTML_LANG).toEqual({ ar: "ar-PS", en: "en-PS" });
  });

  it("pins Western digits in every locale's tag (D-024)", () => {
    for (const locale of LOCALES) {
      expect(INTL_TAG[locale]).toMatch(/-PS-u-nu-latn$/);
      expect(localeOf(INTL_TAG[locale])).toBe(locale);
    }
    expect(() => localeOf("fr-FR")).toThrow();
  });

  it("recognises only configured locales", () => {
    expect(isLocale("ar")).toBe(true);
    expect(isLocale("fr")).toBe(false);
    expect(isLocale(undefined)).toBe(false);
  });

  it("keeps the page's query when the language changes (M-027)", () => {
    const params = new URLSearchParams("start=2026-09-05&end=2026-12-04&part=held&page=2");
    expect(queryOf(params.entries())).toEqual({ start: "2026-09-05", end: "2026-12-04", part: "held", page: "2" });
    expect(queryOf(new URLSearchParams("").entries())).toEqual({});
    expect(queryOf(new URLSearchParams("b=1&b=2&b=3").entries())).toEqual({ b: ["1", "2", "3"] });
  });
});
