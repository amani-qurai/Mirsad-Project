// Branch figures for a date range, as the API sends them (GET /aggregates/branches, M-018,
// D-035), and what each figure is missing, as lines the screen words (IMPACT §3.1).
// Money arrives as decimal strings and is formatted by the shared helpers (NN-4).

export type Withheld = "unverified" | "not_open" | "no_trading_days" | "days_missing" | "held";
export type NotRanked = "held" | "days_missing" | "no_figures" | "unverified";

type Completeness = {
  outside_product: { rows: number; amount: string };
  held: { rows: number; amount: string; rows_date_unknown: number };
  rejected: { rows: number; amount: string; rows_amount_unknown: number; rows_date_unknown: number };
  files_unread: number;
  files_unusable: number;
  files_without_returns: number;
};

export type BranchBlock = {
  total: string;
  /** The total per hour the branch was due to trade (M-022); null when it had no hours. */
  per_hour: string | null;
  rows: number;
  completeness: Completeness & {
    days: {
      trading: number;
      without_figures: string[];
      not_yet: number;
      /** Hours the branch was due to trade on its trading days, and a standard day's (M-030). */
      hours: string;
      standard_hours: string;
      hours_known: boolean;
      /** Days a holiday or closure on record shut the branch (M-032): not missing. */
      closed: { day: string; kind: "holiday" | "closure"; name: string }[];
    };
  };
  unverified: { rows: number; total: string };
};

export type AllBlock = {
  total: string;
  rows: number;
  completeness: Completeness & { days: { branches_with_days_missing: string[] }; branches_without_figures: string[] };
  unverified: { rows: number; total: string; branches: string[] };
};

export type Change = { amount: string; rate: string | null };

/** What makes a figure unfair to set beside another's or its own last period (M-022, D-041). */
export type Marker =
  | { code: "short_hours"; hours: string; standard: string; deficit: string }
  | { code: "closed_days"; period: "current" | "previous"; days: number }
  | { code: "hours_differ"; current: string; previous: string };

export type BranchFigure = {
  branch: string;
  rank: number | null;
  not_ranked: NotRanked | null;
  current: BranchBlock;
  previous: BranchBlock;
  change: Change | null;
  /** The same change per trading hour: the fairer one when the hours differ. */
  change_per_hour: Change | null;
  change_withheld: Withheld | null;
  rank_per_hour: number | null;
  markers: Marker[];
};

export type Figures = {
  period: { start: string; end: string };
  comparison: { start: string; end: string };
  branches: BranchFigure[];
  all: {
    current: AllBlock;
    previous: AllBlock;
    change: Change | null;
    change_withheld: Withheld | null;
    markers: { code: "closed_days"; branches: string[] }[];
  };
};

/** One thing a figure is missing. `key` names its sentence under dashboard.lines. */
export type Line = {
  key: string;
  tone: "held" | "rejected" | "unverified" | "muted";
  count?: number;
  amount?: string;
  dates?: string[];
  branches?: string[];
  /** A holiday's or closure's name, as a person wrote it. */
  name?: string;
  /** The part of the figure these lines open to (M-021), when they are lines at all. */
  part?: Part;
};

// ── A figure, opened to its lines (M-021, D-037) ─────────────────────────────────────

export const PARTS = ["total", "outside_product", "held", "rejected"] as const;
export type Part = (typeof PARTS)[number];

export function isPart(value: unknown): value is Part {
  return typeof value === "string" && (PARTS as readonly string[]).includes(value);
}

export type FigureLine = {
  upload_id: number;
  file_name: string;
  line: number;
  header: (string | null)[] | null;
  cells: (string | number | null)[];
  sale_date: string | null;
  amount: string | null;
  severity: "warning" | "held" | "rejected" | null;
  in_total: boolean;
  in_product: boolean;
  unverified: boolean;
  /** Why the line is where it is. `whole_file`: a reason given once for its file (VAT). */
  findings: { code: string; severity: "warning" | "held" | "rejected"; whole_file: boolean }[];
};

export type FigureLines = {
  branch: string;
  period: Range;
  part: Part;
  rows: number;
  amount: string;
  rows_amount_unknown: number;
  page: number;
  pages: number;
  lines: FigureLine[];
};

/** A line's cells beside the names its file gave them, empty cells left out: the line as a
 * person would find it in the file. A cell beyond the header keeps its position as its name. */
export function labelledCells(header: FigureLine["header"], cells: FigureLine["cells"]): { name: string; value: string }[] {
  return cells.flatMap((cell, i) => {
    if (cell === null || cell === "") return [];
    const name = header?.[i];
    return [{ name: name ? String(name) : `#${i + 1}`, value: String(cell) }];
  });
}

const positive = (amount: string) => /[1-9]/.test(amount);

/** What a branch's figure is missing, the worst first. Empty: the figure is whole. */
export function branchLines(block: BranchBlock): Line[] {
  const c = block.completeness;
  const lines: Line[] = [];
  if (block.unverified.rows > 0) {
    lines.push({ key: "unverified", tone: "unverified", count: block.unverified.rows, amount: block.unverified.total });
  }
  if (c.days.without_figures.length > 0) {
    lines.push({ key: "daysMissing", tone: "held", count: c.days.without_figures.length, dates: c.days.without_figures });
  }
  lines.push(...shared(c));
  // Closed by a holiday or closure on record: said, so a fall over those days is not read
  // as the branch's (M-032). One line per holiday, with its days.
  const byName = new Map<string, string[]>();
  for (const closed of c.days.closed ?? []) byName.set(closed.name, [...(byName.get(closed.name) ?? []), closed.day]);
  for (const [name, dates] of byName) lines.push({ key: "closed", tone: "muted", count: dates.length, name, dates });
  if (c.days.not_yet > 0) lines.push({ key: "notYet", tone: "muted", count: c.days.not_yet });
  return lines;
}

/** What every branch added together is missing. */
export function allLines(block: AllBlock): Line[] {
  const c = block.completeness;
  const lines: Line[] = [];
  if (block.unverified.branches.length > 0) {
    lines.push({ key: "allUnverified", tone: "unverified", amount: block.unverified.total, branches: block.unverified.branches });
  }
  if (c.branches_without_figures.length > 0) {
    lines.push({ key: "branchesWithoutFigures", tone: "held", branches: c.branches_without_figures });
  }
  const partial = c.days.branches_with_days_missing.filter((b) => !c.branches_without_figures.includes(b));
  if (partial.length > 0) lines.push({ key: "branchesDaysMissing", tone: "held", branches: partial });
  lines.push(...shared(c));
  return lines;
}

function shared(c: Completeness): Line[] {
  const lines: Line[] = [];
  if (c.held.rows > 0) lines.push({ key: "held", tone: "held", count: c.held.rows, amount: c.held.amount, part: "held" });
  if (c.held.rows_date_unknown > 0) lines.push({ key: "heldDateUnknown", tone: "held", count: c.held.rows_date_unknown, part: "held" });
  if (c.files_unread > 0) lines.push({ key: "filesUnread", tone: "rejected", count: c.files_unread });
  if (c.files_unusable > 0) lines.push({ key: "filesUnusable", tone: "rejected", count: c.files_unusable });
  // Rejected lines with an amount, and those without one, each counted once: "3 lines worth
  // ₪0.00" would say the amount is known to be nothing.
  const withAmount = c.rejected.rows - c.rejected.rows_amount_unknown;
  if (withAmount > 0) {
    lines.push({ key: "rejected", tone: "rejected", count: withAmount, amount: c.rejected.amount, part: "rejected" });
  }
  if (c.rejected.rows_amount_unknown > 0) {
    lines.push({ key: "rejectedAmountUnknown", tone: "rejected", count: c.rejected.rows_amount_unknown, part: "rejected" });
  }
  if (c.outside_product.rows > 0) {
    lines.push({ key: "outsideProduct", tone: "muted", count: c.outside_product.rows, amount: c.outside_product.amount, part: "outside_product" });
  }
  if (c.files_without_returns > 0) lines.push({ key: "noReturns", tone: "muted", count: c.files_without_returns });
  return lines;
}

/** Whether a change went up, down or nowhere: said in words and an arrow, never colour alone. */
export function direction(change: Change): "up" | "down" | "flat" {
  if (!positive(change.amount)) return "flat";
  return change.amount.startsWith("-") ? "down" : "up";
}

// ── Ranges ────────────────────────────────────────────────────────────────────────

const ISO = /^\d{4}-\d{2}-\d{2}$/;
const DAY_MS = 86_400_000;

export function isDay(value: unknown): value is string {
  if (typeof value !== "string" || !ISO.test(value)) return false;
  return new Date(`${value}T00:00:00Z`).toISOString().startsWith(value);
}

/** A calendar day plus some days, on the calendar alone (no clock, no time zone). */
export function addDays(day: string, days: number): string {
  return new Date(Date.parse(`${day}T00:00:00Z`) + days * DAY_MS).toISOString().slice(0, 10);
}

export type Range = { start: string; end: string };

/** The ranges offered with one tap, all ending with the latest week files arrived for:
 * that week, the four weeks to it, and the thirteen (a quarter). Any other range is typed. */
export function presets(latestWeekStart: string | null): { key: "week" | "fourWeeks" | "quarter"; range: Range }[] {
  if (!latestWeekStart || !isDay(latestWeekStart)) return [];
  const end = addDays(latestWeekStart, 6);
  return [
    { key: "week", range: { start: latestWeekStart, end } },
    { key: "fourWeeks", range: { start: addDays(latestWeekStart, -21), end } },
    { key: "quarter", range: { start: addDays(latestWeekStart, -84), end } },
  ];
}

/** Today on the branches' calendar (Asia/Hebron), as YYYY-MM-DD. */
export function todayIn(timeZone: string, now: Date = new Date()): string {
  // en-CA writes a date as YYYY-MM-DD; used only to compare days, never shown.
  return new Intl.DateTimeFormat("en-CA", { timeZone, numberingSystem: "latn" }).format(now);
}

/** The latest week files arrived for that has begun: a file named for a week still to come
 * is a mistake in its name, and the first screen should not open on it. */
export function latestStarted(weekStarts: string[], today: string): string | null {
  return weekStarts.filter((start) => isDay(start) && start <= today).sort().at(-1) ?? null;
}

/** The range asked for in the address, or the latest week with files; null when neither. */
export function chosenRange(params: { start?: unknown; end?: unknown }, latestWeekStart: string | null): Range | null {
  if (isDay(params.start) && isDay(params.end)) return { start: params.start, end: params.end };
  return presets(latestWeekStart)[0]?.range ?? null;
}

/** The markers in the order a reader needs them: what changed between the two periods
 * first (it bears on the change shown), then what the branch always carries. */
export function orderedMarkers(markers: Marker[]): Marker[] {
  const rank = { hours_differ: 0, closed_days: 1, short_hours: 2 } as const;
  return [...markers].sort((a, b) => rank[a.code] - rank[b.code]);
}

// ── A branch, week by week (M-019, D-042) ─────────────────────────────────────────────

export type BranchWeek = {
  start: string;
  end: string;
  total: string;
  per_hour: string | null;
  hours: string;
  standard_hours: string;
  days_missing: number;
  not_yet: number;
  held_rows: number;
  closed_days: number;
  unverified: boolean;
  has_figures: boolean;
};

export type BranchWeeks = { branch: string; period: Range; weeks: BranchWeek[] };

export type WeekNote = "noFigures" | "daysMissing" | "held" | "notYet" | "unverified" | "closed";

/** How a week is drawn, and why. Only a whole week is drawn as a value: a week missing days,
 * waiting on an answer, still running or hand-recorded is a gap marked "incomplete", never a
 * low point (Qalqilya's held weeks drew as ₪0, a collapse that never happened). A whole week
 * with days closed is drawn, marked "unfair" to set beside the others (ANSWERS §7). */
export function weekPoint(week: BranchWeek): { value: string | null; flag: "incomplete" | "unfair" | null; notes: WeekNote[] } {
  const notes: WeekNote[] = [];
  if (!week.has_figures) notes.push("noFigures");
  else if (week.days_missing > 0) notes.push("daysMissing");
  if (week.held_rows > 0) notes.push("held");
  if (week.not_yet > 0) notes.push("notYet");
  if (week.unverified) notes.push("unverified");
  if (week.closed_days > 0) notes.push("closed");
  const incomplete = notes.some((n) => n !== "closed");
  return {
    value: incomplete ? null : week.total,
    flag: incomplete ? "incomplete" : week.closed_days > 0 ? "unfair" : null,
    notes,
  };
}
