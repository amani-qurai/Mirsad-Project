// The resolve queue and the answers on record, as the API sends them (M-014, M-016).

type Context = Record<string, string | number>;

export type ProductQuestion = {
  code: string;
  spelling: string;
  product_code: string | null;
  spellings: string[];
  branches: string[];
  rows: number;
  amount_in_totals: string;
  candidates: { product_id: number; name: string }[];
  answerable: boolean;
};

export type FileQuestion = {
  code: string;
  upload_id: number;
  file_name: string;
  branch: string;
  rows: number;
  whole_file: boolean;
  context: Context;
  answerable: boolean;
};

export type Queue = {
  counts: { product_questions: number; product_rows: number; other_questions: number };
  products: ProductQuestion[];
  other: FileQuestion[];
};

export type Answer = {
  id: number;
  kind: "product" | "vat" | "date_format";
  spelling: string | null;
  product_code: string | null;
  product_id: number | null;
  product_name: string | null;
  created_product: boolean | null;
  branch: string | null;
  file_name: string | null;
  vat_rate: string | null;
  upload_id: number | null;
  date_order: string | null;
  decided_by: string;
  decided_by_name: string | null;
  decided_at: string;
  reversed_by: string | null;
  reversed_by_name: string | null;
  reversed_at: string | null;
  rows_settled: number;
  files_settled: number;
};

/** VAT is answered once per branch (D-021): its files are one question. */
export function vatByBranch(other: FileQuestion[]): { branch: string; rate: string; files: FileQuestion[] }[] {
  const byBranch = new Map<string, FileQuestion[]>();
  for (const q of other) {
    if (q.code !== "FILE_AMOUNTS_EX_VAT" || !q.answerable) continue;
    byBranch.set(q.branch, [...(byBranch.get(q.branch) ?? []), q]);
  }
  return [...byBranch].map(([branch, files]) => ({
    branch,
    rate: String(files[0].context.suggested_rate ?? ""),
    files,
  }));
}

/** A percentage typed by a person (16, 16.5, ١٦) as the fraction the API takes ("0.16"),
 * or null if it is not a rate between 0 and 100. Never guessed (D-021). */
export function rateFromPercent(typed: string): string | null {
  const western = typed.trim().replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x0660)).replace("٫", ".");
  if (!/^\d{1,2}(\.\d{1,2})?$/.test(western)) return null;
  const [whole, fraction = ""] = western.split(".");
  const hundredths = Number(whole) * 100 + Number(fraction.padEnd(2, "0"));
  if (hundredths <= 0 || hundredths >= 10000) return null;
  return `0.${String(hundredths).padStart(4, "0")}`.replace(/0+$/, "").replace(/\.$/, "");
}

/** The fraction the API sent ("0.16") as the percentage a person reads and edits ("16"). */
export function percentFromRate(rate: string): string {
  const match = /^0\.(\d{1,4})$/.exec(rate);
  if (!match) return "";
  const hundredths = Number(match[1].padEnd(4, "0"));
  const whole = Math.floor(hundredths / 100);
  const rest = hundredths % 100;
  return rest === 0 ? String(whole) : `${whole}.${String(rest).padStart(2, "0").replace(/0$/, "")}`;
}
