import { describe, expect, it } from "vitest";
import { closureFrom, inForceFirst, type Closure } from "./closures";

const FORM = { branch: "jenin", starts_on: "2026-10-12", ends_on: "2026-10-15", kind: "closure", name: " إغلاق الطرق ", every_year: false };

describe("a closure typed into the form", () => {
  it("is sent as the API takes it, the name trimmed", () => {
    expect(closureFrom(FORM)).toEqual({ ok: true, value: { ...FORM, name: "إغلاق الطرق" } });
  });

  it("with no branch chosen is every branch's", () => {
    const all = closureFrom({ ...FORM, branch: "" });
    expect(all.ok && all.value.branch).toBeNull();
  });

  it("is not sent when it ends before it starts, or has no name", () => {
    expect(closureFrom({ ...FORM, ends_on: "2026-10-11" })).toEqual({ ok: false, why: "dates" });
    expect(closureFrom({ ...FORM, ends_on: "" })).toEqual({ ok: false, why: "dates" });
    expect(closureFrom({ ...FORM, name: "   " })).toEqual({ ok: false, why: "name" });
  });
});

describe("the record", () => {
  const c = (id: number, withdrawn: boolean): Closure => ({
    id, branch: null, starts_on: "2026-10-12", ends_on: "2026-10-15", every_year: false, kind: "closure", name: "x",
    created_at: "2026-12-06T10:00:00Z", created_by: "rania", created_by_name: "رانيا",
    withdrawn_at: withdrawn ? "2026-12-06T11:00:00Z" : null, withdrawn_by: withdrawn ? "rania" : null,
    withdrawn_by_name: withdrawn ? "رانيا" : null,
  });

  it("shows what is in force before what was taken back", () => {
    expect(inForceFirst([c(1, true), c(2, false), c(3, true), c(4, false)]).map((x) => x.id)).toEqual([2, 4, 1, 3]);
  });
});
