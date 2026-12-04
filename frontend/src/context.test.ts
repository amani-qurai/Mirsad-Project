import { describe, expect, it } from "vitest";
import { wordContext } from "./context";
import { formatPercent } from "./format";

const NAMES = new Map([["qalqilya", "قلقيلية"]]);

describe("a finding's values, in the reader's form", () => {
  it("names the branch, and shows the rate as a percentage (Qalqilya's VAT question)", () => {
    const worded = wordContext({ file: "qalqilya-2026-11-01.xlsx", branch: "qalqilya", suggested_rate: "0.16" }, "ar", NAMES);
    expect(worded).toEqual({ file: "qalqilya-2026-11-01.xlsx", branch: "قلقيلية", suggested_rate: formatPercent("ar", "0.16") });
    expect(worded.suggested_rate).toMatch(/^16\D*%/);
  });

  it("formats an amount in shekels and a date on the Hebron calendar", () => {
    const worded = wordContext({ total: "1250.50", date: "2026-11-03", rows: 4 }, "en", NAMES);
    expect(worded).toEqual({ total: "₪1,250.50", date: "Nov 3, 2026", rows: 4 });
  });

  it("shows a range's start and end, and a week, as days (RANGE_INVALID, WEEK_NOT_FOUND)", () => {
    expect(wordContext({ start: "2026-11-14", end: "2026-11-07", week: "2026-11-01" }, "en", NAMES)).toEqual({
      start: "Nov 14, 2026", end: "Nov 7, 2026", week: "Nov 1, 2026",
    });
  });

  it("leaves a branch it does not know as it came, rather than hiding it", () => {
    expect(wordContext({ branch: "gaza" }, "en", NAMES)).toEqual({ branch: "gaza" });
  });
});
