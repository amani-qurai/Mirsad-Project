import { describe, expect, it } from "vitest";
import {
  addDays, allLines, orderedMarkers, weekPoint, type BranchWeek, isPart, labelledCells, branchLines, chosenRange, direction, isDay, latestStarted, presets, todayIn,
  type AllBlock, type BranchBlock,
} from "./aggregates";

function block(over: Partial<BranchBlock["completeness"]> = {}, unverified = { rows: 0, total: "0.00" }): BranchBlock {
  return {
    total: "100.00",
    per_hour: "1.52",
    rows: 4,
    unverified,
    completeness: {
      outside_product: { rows: 0, amount: "0.00" },
      held: { rows: 0, amount: "0.00", rows_date_unknown: 0 },
      rejected: { rows: 0, amount: "0.00", rows_amount_unknown: 0, rows_date_unknown: 0 },
      days: { trading: 6, without_figures: [], not_yet: 0, hours: "66", standard_hours: "66", hours_known: true, closed: [] },
      files_unread: 0,
      files_unusable: 0,
      files_without_returns: 0,
      ...over,
    },
  };
}

describe("what a branch's figure is missing", () => {
  it("is nothing when the figure is whole", () => {
    expect(branchLines(block())).toEqual([]);
  });

  it("says the client's sentence: rows with no product, and what they are worth", () => {
    expect(branchLines(block({ outside_product: { rows: 34, amount: "2100.00" } }))).toEqual([
      { key: "outsideProduct", tone: "muted", count: 34, amount: "2100.00", part: "outside_product" },
    ]);
  });

  it("puts what keeps a figure out of the ranking first", () => {
    const lines = branchLines(
      block(
        {
          outside_product: { rows: 2, amount: "5.00" },
          held: { rows: 1, amount: "100.00", rows_date_unknown: 1 },
          days: { trading: 6, without_figures: ["2026-11-14", "2026-11-15"], not_yet: 2, hours: "66", standard_hours: "66", hours_known: true, closed: [] },
          rejected: { rows: 3, amount: "8.00", rows_amount_unknown: 1, rows_date_unknown: 0 },
          files_unread: 1,
        },
        { rows: 1, total: "50.00" },
      ),
    );
    expect(lines.map((l) => l.key)).toEqual([
      "unverified", "daysMissing", "held", "heldDateUnknown", "filesUnread", "rejected", "rejectedAmountUnknown",
      "outsideProduct", "notYet",
    ]);
    expect(lines[1].dates).toEqual(["2026-11-14", "2026-11-15"]);
  });
});

describe("rejected lines", () => {
  it("are counted once: those with an amount, and those without one", () => {
    const some = branchLines(block({ rejected: { rows: 3, amount: "8.00", rows_amount_unknown: 1, rows_date_unknown: 0 } }));
    expect(some).toEqual([
      { key: "rejected", tone: "rejected", count: 2, amount: "8.00", part: "rejected" },
      { key: "rejectedAmountUnknown", tone: "rejected", count: 1, part: "rejected" },
    ]);
  });

  it("never say they are worth nothing when their amount could not be read", () => {
    const none = branchLines(block({ rejected: { rows: 3, amount: "0.00", rows_amount_unknown: 3, rows_date_unknown: 0 } }));
    expect(none).toEqual([{ key: "rejectedAmountUnknown", tone: "rejected", count: 3, part: "rejected" }]);
  });
});

describe("what every branch together is missing", () => {
  const all: AllBlock = {
    total: "1000.00",
    rows: 10,
    unverified: { rows: 1, total: "50.00", branches: ["tulkarem"] },
    completeness: {
      ...block().completeness,
      days: { branches_with_days_missing: ["hebron", "jenin"] },
      branches_without_figures: ["hebron"],
    },
  };

  it("names the hand-recorded branches, those with nothing, and those with days missing, once each", () => {
    expect(allLines(all)).toEqual([
      { key: "allUnverified", tone: "unverified", amount: "50.00", branches: ["tulkarem"] },
      { key: "branchesWithoutFigures", tone: "held", branches: ["hebron"] },
      { key: "branchesDaysMissing", tone: "held", branches: ["jenin"] },
    ]);
  });
});

describe("a change", () => {
  it("is up, down or flat, read from the amount", () => {
    expect(direction({ amount: "7.50", rate: "0.15" })).toBe("up");
    expect(direction({ amount: "-57.50", rate: "-0.5" })).toBe("down");
    expect(direction({ amount: "0.00", rate: "0" })).toBe("flat");
    expect(direction({ amount: "-0.00", rate: null })).toBe("flat");
  });
});

describe("the range", () => {
  it("accepts only real calendar days", () => {
    expect(isDay("2026-11-14")).toBe(true);
    expect(isDay("2026-02-30")).toBe(false);
    expect(isDay("14/11/2026")).toBe(false);
    expect(isDay(undefined)).toBe(false);
  });

  it("adds days on the calendar alone", () => {
    expect(addDays("2026-11-14", 6)).toBe("2026-11-20");
    expect(addDays("2026-03-01", -1)).toBe("2026-02-28");
  });

  it("offers the latest week, four weeks and a quarter, all ending with that week", () => {
    expect(presets("2026-11-14")).toEqual([
      { key: "week", range: { start: "2026-11-14", end: "2026-11-20" } },
      { key: "fourWeeks", range: { start: "2026-10-24", end: "2026-11-20" } },
      { key: "quarter", range: { start: "2026-08-22", end: "2026-11-20" } },
    ]);
    expect(presets(null)).toEqual([]);
  });

  it("is the one asked for, or else the latest week with files", () => {
    expect(chosenRange({ start: "2026-10-01", end: "2026-12-31" }, "2026-11-14")).toEqual({ start: "2026-10-01", end: "2026-12-31" });
    expect(chosenRange({ start: "nonsense", end: "2026-12-31" }, "2026-11-14")).toEqual({ start: "2026-11-14", end: "2026-11-20" });
    expect(chosenRange({}, null)).toBeNull();
  });
});

describe("the first range shown", () => {
  it("is the latest week that has begun, not one a file's name puts in the future", () => {
    expect(latestStarted(["2026-12-26", "2026-11-14", "2026-11-07"], "2026-12-05")).toBe("2026-11-14");
    expect(latestStarted(["2026-12-26"], "2026-12-05")).toBeNull();
  });

  it("knows today on Hebron's calendar, not the computer's", () => {
    // 22:30 UTC on 1 November is half past midnight on 2 November in Hebron.
    expect(todayIn("Asia/Hebron", new Date("2026-11-01T22:30:00Z"))).toBe("2026-11-02");
  });
});

describe("a figure opened to its lines", () => {
  it("knows its four parts, and nothing else", () => {
    expect(["total", "outside_product", "held", "rejected"].every(isPart)).toBe(true);
    expect(isPart("everything")).toBe(false);
  });

  it("shows a line's cells beside the names its file gave them, empty ones left out", () => {
    expect(labelledCells(["TXN_ID", "TRX_DATE", "NOTES"], ["1", "2026-11-14", null])).toEqual([
      { name: "TXN_ID", value: "1" },
      { name: "TRX_DATE", value: "2026-11-14" },
    ]);
    expect(labelledCells(["A"], ["x", "y"])).toEqual([{ name: "A", value: "x" }, { name: "#2", value: "y" }]);
    expect(labelledCells(null, [5])).toEqual([{ name: "#1", value: "5" }]);
  });
});

describe("days a holiday shut", () => {
  it("are said once per holiday, with its days, after what is missing", () => {
    const shut = block({
      days: {
        trading: 5, without_figures: [], not_yet: 0, hours: "55", standard_hours: "55", hours_known: true,
        closed: [{ day: "2026-12-24", kind: "holiday", name: "عيد الميلاد" }],
      },
    });
    expect(branchLines(shut)).toEqual([
      { key: "closed", tone: "muted", count: 1, name: "عيد الميلاد", dates: ["2026-12-24"] },
    ]);
  });
});

describe("fairness markers", () => {
  it("put what changed between the periods before what the branch always carries", () => {
    const ordered = orderedMarkers([
      { code: "short_hours", hours: "61", standard: "66", deficit: "0.0758" },
      { code: "closed_days", period: "current", days: 4 },
      { code: "hours_differ", current: "22", previous: "66" },
    ]);
    expect(ordered.map((m) => m.code)).toEqual(["hours_differ", "closed_days", "short_hours"]);
  });
});

describe("a week on the chart", () => {
  const week = (over: Partial<BranchWeek> = {}): BranchWeek => ({
    start: "2026-10-10", end: "2026-10-16", total: "20.00", per_hour: "0.91", hours: "22", standard_hours: "22",
    days_missing: 0, not_yet: 0, held_rows: 0, closed_days: 0, unverified: false, has_figures: true, ...over,
  });

  it("is plain when whole", () => {
    expect(weekPoint(week())).toEqual({ value: "20.00", flag: null, notes: [] });
  });

  it("is unfair to set beside the others when days were closed", () => {
    expect(weekPoint(week({ closed_days: 4 }))).toEqual({ value: "20.00", flag: "unfair", notes: ["closed"] });
  });

  it("is a gap marked incomplete when days are missing or money waits, never a low point", () => {
    expect(weekPoint(week({ days_missing: 2, closed_days: 1 }))).toMatchObject({ value: null, flag: "incomplete" });
    expect(weekPoint(week({ held_rows: 3, total: "0.00" }))).toEqual({ value: null, flag: "incomplete", notes: ["held"] });
  });

  it("is a gap, never a zero, when nothing usable arrived", () => {
    expect(weekPoint(week({ has_figures: false, total: "0.00", days_missing: 6 }))).toEqual({
      value: null, flag: "incomplete", notes: ["noFigures"],
    });
  });
});
