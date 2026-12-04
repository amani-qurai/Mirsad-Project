import { describe, expect, it } from "vitest";
import ar from "../../messages/ar.json";
import en from "../../messages/en.json";
import { ATTENTION, addMoney } from "./reports";

describe("money in the report", () => {
  it("adds exactly, where floating point would not", () => {
    expect(addMoney("0.10", "0.20")).toBe("0.30");
    expect(addMoney("116731.15", "8300.96")).toBe("125032.11");
    expect(addMoney("12.5", "-20.00")).toBe("-7.50");
    expect(addMoney("0.00")).toBe("0.00");
  });

  it("refuses something that is not an amount, rather than counting it as zero", () => {
    expect(() => addMoney("12,50")).toThrow();
  });
});

describe("the report's words", () => {
  it("names every step of the order, in both languages", () => {
    for (const step of ATTENTION) {
      expect(en.report.attention).toHaveProperty(step);
      expect(ar.report.attention).toHaveProperty(step);
    }
  });

  it("has a short reason for every finding the pipeline records", () => {
    const findings = Object.keys(en.errors).filter((code) => /^(FILE|ROW|TXN|DATE|PRODUCT)_/.test(code) && !code.endsWith("_NOT_OPEN") && !code.endsWith("_NOT_FOUND"));
    expect(findings.length).toBeGreaterThan(25);
    for (const code of findings) {
      expect(en.reasons).toHaveProperty(code);
      expect(ar.reasons).toHaveProperty(code);
    }
  });
});
