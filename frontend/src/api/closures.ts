// Holidays and closures on record, as the API sends them (GET /closures, M-031, D-040).

export type Closure = {
  id: number;
  branch: string | null; // null: every branch
  starts_on: string;
  ends_on: string;
  every_year: boolean;
  kind: "holiday" | "closure";
  name: string;
  created_at: string;
  created_by: string | null; // null: from the client's own letters
  created_by_name: string | null;
  withdrawn_at: string | null;
  withdrawn_by: string | null;
  withdrawn_by_name: string | null;
};

export type NewClosure = {
  branch: string | null;
  starts_on: string;
  ends_on: string;
  kind: "holiday" | "closure";
  name: string;
  every_year: boolean;
};

/** What the form holds, as the API takes it, or why it cannot be sent yet. The API checks
 * again; this only saves a round trip for what is plainly not a closure. */
export function closureFrom(form: {
  branch: string; starts_on: string; ends_on: string; kind: string; name: string; every_year: boolean;
}): { ok: true; value: NewClosure } | { ok: false; why: "dates" | "name" | "kind" } {
  if (!form.starts_on || !form.ends_on || form.starts_on > form.ends_on) return { ok: false, why: "dates" };
  if (form.kind !== "holiday" && form.kind !== "closure") return { ok: false, why: "kind" };
  const name = form.name.trim();
  if (!name) return { ok: false, why: "name" };
  return {
    ok: true,
    value: {
      branch: form.branch === "" ? null : form.branch,
      starts_on: form.starts_on,
      ends_on: form.ends_on,
      kind: form.kind,
      name,
      every_year: form.every_year,
    },
  };
}

/** In force first, then withdrawn; within each, the latest days first (the API's order). */
export function inForceFirst(closures: Closure[]): Closure[] {
  return [...closures.filter((c) => c.withdrawn_at === null), ...closures.filter((c) => c.withdrawn_at !== null)];
}
