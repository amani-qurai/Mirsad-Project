// The weekly data quality report as the API sends it (GET /reports/…, D-031).
// Money arrives as decimal strings and is formatted by the shared helpers (NN-4).

export const ATTENTION = ["unread", "unusable", "held", "rejected", "questions", "warning", "clean", "copy"] as const;
export type Attention = (typeof ATTENTION)[number];
export type Severity = "warning" | "held" | "rejected";

export type Weeks = {
  weeks: { start: string; end: string | null; files: number; branches: number }[];
  undated: { upload_id: number; file_name: string; branch: string; received_at: string }[];
};

type Money = { in_totals: string; held_from_totals: string; rejected: string; outside_product_figures: string };
type Rows = {
  rows_in: number;
  rows_kept: number;
  rows_rejected: number;
  rows_held: number;
  rows_held_from_totals: number;
  rows_in_totals: number;
  rows_in_product_figures: number;
  rows_needing_a_look: number;
};

export type WeekFile = {
  upload_id: number;
  branch: string;
  file_name: string;
  status: "received" | "processing" | "read" | "failed";
  duplicate_of: number | null;
  /** Hand-recorded (M-034): read and shown, never added to another branch's figure. */
  unverified: boolean;
  attention: Attention;
  rows: Rows;
  dates_inferred_rows: number;
  worth: Money;
  file_findings: { code: string; severity: Severity; context: Record<string, string | number> }[];
  row_codes: Record<string, { severity: Severity; rows: number }>;
};

export type Week = {
  week: { start: string; end: string };
  files: WeekFile[];
  branches_missing: string[];
  by_attention: Record<Attention, number>;
  rows: Rows;
  worth: Money;
  unverified: { branches: string[]; rows_in_totals: number; in_totals: string };
  codes: Record<string, { severity: Severity; rows: number; files: number; informational: boolean }>;
};

/** What a file is missing from its branch total: held out of it, and rejected. */
export function missingFromTotal(file: WeekFile): string {
  return addMoney(file.worth.held_from_totals, file.worth.rejected);
}

/** Adds decimal amounts exactly, in agorot, never through floating point. */
export function addMoney(...amounts: string[]): string {
  let agorot = 0n;
  for (const amount of amounts) {
    const match = /^(-?)(\d+)(?:\.(\d{1,2}))?$/.exec(amount.trim());
    if (!match) throw new Error(`Not an amount: ${amount}`);
    const value = BigInt(match[2]) * 100n + BigInt((match[3] ?? "").padEnd(2, "0") || "0");
    agorot += match[1] ? -value : value;
  }
  const sign = agorot < 0n ? "-" : "";
  const abs = agorot < 0n ? -agorot : agorot;
  return `${sign}${abs / 100n}.${String(abs % 100n).padStart(2, "0")}`;
}
