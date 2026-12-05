import { describe, expect, it } from "vitest";
import { formatCompactCurrency, formatCurrency, formatDate, formatShortDate, formatList, formatListParts, formatNumber, formatPercent } from "./format";
import { LOCALES } from "./locale";

const ARABIC_INDIC = /[٠-٩۰-۹]/;

describe("shared Intl helpers (NN-4)", () => {
  it("never renders Arabic-Indic digits, in either locale (D-024)", () => {
    for (const locale of LOCALES) {
      for (const text of [
        formatCurrency(locale, "2100"),
        formatNumber(locale, 1234567.5),
        formatPercent(locale, "0.16"),
        formatDate(locale, "2026-12-05T10:00:00Z"),
      ]) {
        expect(text).not.toMatch(ARABIC_INDIC);
      }
    }
  });

  it("formats shekels with the symbol and two decimals", () => {
    expect(formatCurrency("ar", "2100")).toContain("2,100.00");
    expect(formatCurrency("ar", "2100")).toContain("₪");
    expect(formatCurrency("en", "2100")).toContain("₪2,100.00");
  });

  it("formats a decimal string exactly, without floating point", () => {
    // 0.1 + 0.2 style drift would show here; the API sends amounts as strings.
    expect(formatNumber("en", "12345678901234.56")).toBe("12,345,678,901,234.56");
    expect(formatCurrency("en", "0.30")).toBe("₪0.30");
  });

  it("formats a fraction as a percentage", () => {
    expect(formatPercent("en", "0.16")).toBe("16%");
    expect(formatPercent("en", 0.125)).toBe("12.5%");
  });

  it("dates fall on the Hebron calendar day, not UTC's", () => {
    // 22:30 UTC on 5 Dec is 00:30 on 6 Dec in Hebron (UTC+2 in winter).
    expect(formatDate("en", "2026-12-05T22:30:00Z")).toBe("Dec 6, 2026");
    expect(formatDate("en", "2026-12-05T21:30:00Z")).toBe("Dec 5, 2026");
  });

  it("joins names the way each language does", () => {
    expect(formatList("en", ["Jenin", "Salfit", "Jericho"])).toBe("Jenin, Salfit, and Jericho");
    expect(formatList("ar", ["جنين", "سلفيت"])).toBe("جنين وسلفيت");
  });

  it("gives the same list as parts, so each name can be isolated", () => {
    const parts = formatListParts("en", ["جنين", "سلفيت"]);
    expect(parts.filter((p) => p.type === "element").map((p) => p.value)).toEqual(["جنين", "سلفيت"]);
    expect(parts.map((p) => p.value).join("")).toBe(formatList("en", ["جنين", "سلفيت"]));
  });
});

describe("an axis tick", () => {
  it("is money in short, with Western digits in both locales", () => {
    expect(formatCompactCurrency("en", 250000)).toBe("₪250K");
    expect(formatCompactCurrency("en", 1250)).toBe("₪1.3K");
    expect(formatCompactCurrency("ar", 250000)).not.toMatch(ARABIC_INDIC);
    expect(formatCompactCurrency("ar", 250000)).toContain("250");
  });
});

describe("an axis day", () => {
  it("is short, with no direction marks to scatter", () => {
    expect(formatShortDate("en", "2026-11-07")).toBe("Nov 7");
    expect(formatShortDate("ar", "2026-11-07")).not.toMatch(/[\u200e\u200f\u061c]/);
    expect(formatShortDate("ar", "2026-11-07")).toContain("7");
  });
});
