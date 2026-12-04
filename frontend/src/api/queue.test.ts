import { describe, expect, it } from "vitest";
import { percentFromRate, rateFromPercent, vatByBranch, type FileQuestion } from "./queue";

function vat(upload_id: number, branch: string, answerable = true): FileQuestion {
  return {
    code: "FILE_AMOUNTS_EX_VAT",
    upload_id,
    file_name: `${branch}-${upload_id}.xlsx`,
    branch,
    rows: 0,
    whole_file: true,
    context: { suggested_rate: "0.16" },
    answerable,
  };
}

describe("the VAT question", () => {
  it("is one question per branch, however many of its files wait on it (D-021)", () => {
    const grouped = vatByBranch([vat(7, "qalqilya"), vat(18, "qalqilya"), vat(9, "jenin")]);
    expect(grouped.map((g) => [g.branch, g.files.length, g.rate])).toEqual([
      ["qalqilya", 2, "0.16"],
      ["jenin", 1, "0.16"],
    ]);
  });

  it("leaves out what cannot be answered on screen", () => {
    expect(vatByBranch([vat(7, "qalqilya", false)])).toEqual([]);
  });
});

describe("a rate typed as a percentage", () => {
  it("becomes the exact fraction the API takes", () => {
    expect(rateFromPercent("16")).toBe("0.16");
    expect(rateFromPercent("17.5")).toBe("0.175");
    expect(rateFromPercent(" ١٦ ")).toBe("0.16");
    expect(rateFromPercent("0.5")).toBe("0.005");
  });

  it("is refused, not guessed, when it is not a rate", () => {
    for (const typed of ["", "0", "100", "16%", "abc", "1.234", "-5"]) {
      expect(rateFromPercent(typed)).toBeNull();
    }
  });

  it("reads back as the percentage a person types", () => {
    expect(percentFromRate("0.16")).toBe("16");
    expect(percentFromRate("0.175")).toBe("17.5");
    expect(percentFromRate("0.1600")).toBe("16");
    expect(percentFromRate("x")).toBe("");
  });
});
