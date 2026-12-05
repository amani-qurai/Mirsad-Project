import { getTranslations, setRequestLocale } from "next-intl/server";
import {
  allLines, branchLines, chosenRange, direction, latestStarted, orderedMarkers, presets, todayIn,
  type BranchFigure, type Change, type Figures, type Line,
} from "../../../src/api/aggregates";
import type { Weeks } from "../../../src/api/reports";
import { apiGet, requireUser } from "../../../src/api/server";
import type { Branch } from "../../../src/api/uploads";
import type { Point } from "../../../src/charts/options";
import { Chart } from "../../../src/components/Chart";
import { ErrorMessage } from "../../../src/components/ErrorMessage";
import { NameList } from "../../../src/components/NameList";
import { formatCurrency, formatDate, formatNumber, formatPercent } from "../../../src/format";
import { Link } from "../../../src/i18n/navigation";
import { MARKET, localeOf, type Locale } from "../../../src/locale";

type Props = {
  params: Promise<{ locale: string }>;
  searchParams: Promise<{ start?: string; end?: string }>;
};
type T = Awaited<ReturnType<typeof getTranslations>>;
type Ctx = { locale: Locale; t: T; names: Map<string, string>; range: { start: string; end: string } };

// How many of a range's missing days are named; the rest are counted (a quarter can miss many).
const DAYS_NAMED = 7;

// Branch totals for any range, with what each is missing in the same block (M-020, D-036).
// The page answers "which branch needs attention" first: branches whose figure is not whole
// come before the ranking, each saying why it is not in it.
export default async function Dashboard({ params, searchParams }: Props) {
  const { locale: tag } = await params;
  setRequestLocale(tag);
  await requireUser();
  const locale = localeOf(tag);
  const t = await getTranslations("dashboard");
  const asked = await searchParams;
  const [weeks, branches] = await Promise.all([apiGet<Weeks>("/reports/weeks"), apiGet<Branch[]>("/branches")]);
  const names = new Map((branches.ok ? branches.data : []).map((b) => [b.code, b.name]));
  const latest = weeks.ok ? latestStarted(weeks.data.weeks.map((w) => w.start), todayIn(MARKET.timeZone)) : null;
  const range = chosenRange(asked, latest);
  const ctx: Ctx = { locale, t, names, range: range ?? { start: "", end: "" } };

  if (range === null) {
    return (
      <main className="page">
        <h1>{t("title")}</h1>
        {weeks.ok ? <p className="notice">{t("noFiles")}</p> : <ErrorMessage error={weeks.error} />}
      </main>
    );
  }

  const found = await apiGet<Figures>(`/aggregates/branches?start=${range.start}&end=${range.end}`);
  const offered = presets(latest);

  return (
    <main className="page dashboard">
      <div className="page-head">
        <h1>{t("title")}</h1>
        <p className="muted">{t("hint")}</p>
      </div>

      <form className="range card" method="get">
        <label className="field">
          <span>{t("from")}</span>
          <input type="date" name="start" defaultValue={range.start} dir="ltr" required />
        </label>
        <label className="field">
          <span>{t("to")}</span>
          <input type="date" name="end" defaultValue={range.end} dir="ltr" required />
        </label>
        <button type="submit" className="button">
          {t("show")}
        </button>
        {offered.length > 0 && (
          <nav className="presets" aria-label={t("presets")}>
            {offered.map((p) => (
              <Link
                key={p.key}
                href={{ pathname: "/dashboard", query: p.range }}
                className={p.range.start === range.start && p.range.end === range.end ? "chosen-preset" : undefined}
              >
                {t(`preset.${p.key}`)}
              </Link>
            ))}
          </nav>
        )}
      </form>

      {!found.ok && <ErrorMessage error={found.error} names={names} />}
      {found.ok && <Board figures={found.data} ctx={ctx} />}
    </main>
  );
}

function Board({ figures, ctx }: { figures: Figures; ctx: Ctx }) {
  const { locale, t } = ctx;
  const period = (p: { start: string; end: string }) =>
    t("period", { start: formatDate(locale, p.start), end: formatDate(locale, p.end) });
  const ranked = figures.branches.filter((b) => b.rank !== null);
  const attention = figures.branches.filter((b) => b.not_ranked !== null && b.not_ranked !== "unverified");
  const unverified = figures.branches.filter((b) => b.not_ranked === "unverified");
  const top = Math.max(...ranked.map((b) => Number(b.current.total)), 0);
  const all = figures.all;

  return (
    <>
      <p className="muted period-line">
        {period(figures.period)} · {t("comparedWith", { period: period(figures.comparison) })}
      </p>

      <section className="card total-block" aria-labelledby="all-title">
        <h2 id="all-title">{t("allTitle")}</h2>
        <p className="big amount">{formatCurrency(locale, all.current.total)}</p>
        <ChangeLine change={all.change} withheld={all.change_withheld} previous={all.previous.total} ctx={ctx} />
        {all.markers.map((m) => (
          <p key={m.code} className="fair">
            {t("markers.allClosed")} <NameList locale={locale} names={m.branches.map((b) => ctx.names.get(b) ?? b)} />
          </p>
        ))}
        <Lines lines={allLines(all.current)} ctx={ctx} />
      </section>

      {attention.length > 0 && (
        <section aria-labelledby="attention-title">
          <h2 id="attention-title">{t("attentionTitle")}</h2>
          <p className="muted">{t("attentionHint")}</p>
          <ol className="branches attention">
            {attention.map((b) => (
              <BranchCard key={b.branch} figure={b} top={top} ctx={ctx} />
            ))}
          </ol>
        </section>
      )}

      <section aria-labelledby="ranked-title">
        <h2 id="ranked-title">{t("rankedTitle")}</h2>
        {ranked.length > 1 && (
          <Chart kind="bar" points={rankedPoints(ranked, ctx)} name={t("chart.sales")}
            summary={t("chart.barSummary", { count: ranked.length })} />
        )}
        {ranked.length === 0 ? (
          <p className="notice held">{t("noneRanked")}</p>
        ) : (
          <ol className="branches">
            {ranked.map((b) => (
              <BranchCard key={b.branch} figure={b} top={top} ctx={ctx} />
            ))}
          </ol>
        )}
      </section>

      {unverified.length > 0 && (
        <section aria-labelledby="unverified-title">
          <h2 id="unverified-title">{t("unverifiedTitle")}</h2>
          <ol className="branches">
            {unverified.map((b) => (
              <BranchCard key={b.branch} figure={b} top={top} ctx={ctx} />
            ))}
          </ol>
        </section>
      )}
    </>
  );
}

/** The ranked branches as bars: only whole figures, each flagged on its own bar when its
 * hours or closed days make it unlike the others (M-019, M-022). */
function rankedPoints(ranked: BranchFigure[], ctx: Ctx): Point[] {
  const { locale, t, names } = ctx;
  return ranked.map((b) => {
    const notes = b.markers.map((m) =>
      m.code === "short_hours"
        ? t("chart.fewerHours", { deficit: formatPercent(locale, m.deficit) })
        : m.code === "closed_days"
          ? t(`markers.closed_${m.period}`, { count: m.days })
          : t("markers.hours_differ", { current: formatNumber(locale, m.current), previous: formatNumber(locale, m.previous) }),
    );
    return {
      label: names.get(b.branch) ?? b.branch,
      value: b.current.total,
      flag: b.markers.length > 0 ? "unfair" : null,
      note: notes.join(" · "),
    };
  });
}

function BranchCard({ figure, top, ctx }: { figure: BranchFigure; top: number; ctx: Ctx }) {
  const { locale, t, names, range } = ctx;
  const lines = branchLines(figure.current);
  // Every figure opens to the lines it came from (M-021, AC-5).
  const open = { pathname: `/dashboard/${figure.branch}`, query: { ...range, part: "total" } };
  const tone = figure.not_ranked ?? "ranked";
  // The bar only for a ranked figure: a bar beside an incomplete one would be read as its size.
  const share = figure.rank !== null && top > 0 ? Math.max(0, Number(figure.current.total) / top) : null;
  return (
    <li className={`card branch ${tone}`}>
      <div className="branch-head">
        {figure.rank !== null ? (
          <span className="rank" aria-label={t("rank", { rank: figure.rank })}>
            {figure.rank}
          </span>
        ) : (
          <span className={`badge ${tone === "no_figures" ? "rejected" : tone}`}>{t(`notRanked.${tone}`)}</span>
        )}
        <strong>
          <Link href={open}>{names.get(figure.branch) ?? figure.branch}</Link>
        </strong>
        <Link href={open} className="amount" title={t("openLines")}>
          {formatCurrency(locale, figure.current.total)}
        </Link>
      </div>
      {/* Per hour only for a whole figure: ₪0.00 an hour for money that waits on an answer
          would mislead exactly as the total would. */}
      {figure.rank !== null && figure.current.per_hour !== null && (
        <p className="per-hour">
          {t("perHour", { amount: formatCurrency(locale, figure.current.per_hour) })}
          {figure.rank_per_hour !== null && figure.rank_per_hour !== figure.rank && (
            <> · {t("rankPerHour", { rank: figure.rank_per_hour })}</>
          )}
        </p>
      )}
      {share !== null && (
        <div className="bar" aria-hidden="true">
          <span style={{ inlineSize: `${(share * 100).toFixed(1)}%` }} />
        </div>
      )}
      <ChangeLine change={figure.change} withheld={figure.change_withheld} previous={figure.previous.total} ctx={ctx} />
      <Markers figure={figure} ctx={ctx} />
      {lines.length > 0 ? <Lines lines={lines} ctx={ctx} branch={figure.branch} /> : <p className="whole">{t("whole")}</p>}
    </li>
  );
}

/** What makes this figure unfair to compare, beside the change, never under the list
 * (ANSWERS §7: "say so on the chart, not underneath it"). */
function Markers({ figure, ctx }: { figure: BranchFigure; ctx: Ctx }) {
  const { locale, t } = ctx;
  if (figure.markers.length === 0) return null;
  const hours = (value: string) => formatNumber(locale, value);
  return (
    <ul className="fair-markers" aria-label={t("markers.label")}>
      {orderedMarkers(figure.markers).map((m, i) => (
        <li key={i} className="fair">
          {m.code === "short_hours" &&
            t("markers.short_hours", {
              hours: hours(m.hours), standard: hours(m.standard), deficit: formatPercent(locale, m.deficit),
            })}
          {m.code === "closed_days" && t(`markers.closed_${m.period}`, { count: m.days })}
          {m.code === "hours_differ" && (
            <>
              {t("markers.hours_differ", { current: hours(m.current), previous: hours(m.previous) })}
              {figure.change_per_hour && (
                <>
                  {" "}
                  <strong>
                    <PerHourChange change={figure.change_per_hour} ctx={ctx} />
                  </strong>
                </>
              )}
            </>
          )}
        </li>
      ))}
    </ul>
  );
}

function PerHourChange({ change, ctx }: { change: Change; ctx: Ctx }) {
  const { locale, t } = ctx;
  const way = direction(change);
  const rate = change.rate === null ? "" : formatPercent(locale, change.rate.replace(/^-/, ""));
  return <>{t(`markers.perHour_${way}`, { rate, hasRate: change.rate === null ? "no" : "yes" })}</>;
}

function ChangeLine({ change, withheld, previous, ctx }: {
  change: Change | null; withheld: string | null; previous: string; ctx: Ctx;
}) {
  const { locale, t } = ctx;
  if (change === null) {
    return <p className="change withheld">{t(`withheld.${withheld ?? "days_missing"}`)}</p>;
  }
  const way = direction(change);
  const unsigned = (value: string) => value.replace(/^-/, "");
  return (
    <p className={`change ${way}`}>
      <span aria-hidden="true">{way === "up" ? "▲" : way === "down" ? "▼" : "●"}</span>{" "}
      {t(`change.${way}`, {
        amount: formatCurrency(locale, unsigned(change.amount)),
        rate: change.rate === null ? "" : formatPercent(locale, unsigned(change.rate)),
        hasRate: change.rate === null ? "no" : "yes",
        previous: formatCurrency(locale, previous),
      })}
    </p>
  );
}

function Lines({ lines, ctx, branch }: { lines: Line[]; ctx: Ctx; branch?: string }) {
  const { locale, t, names, range } = ctx;
  return (
    <ul className="lines">
      {lines.map((line) => {
        const named = line.dates?.slice(0, DAYS_NAMED).map((d) => formatDate(locale, d));
        const more = (line.dates?.length ?? 0) - (named?.length ?? 0);
        return (
          <li key={`${line.key}-${line.name ?? ""}`} className={line.tone}>
            {branch && line.part ? (
              <Link href={{ pathname: `/dashboard/${branch}`, query: { ...range, part: line.part } }}>
                {t(`lines.${line.key}`, {
                  count: line.count ?? 0,
                  amount: line.amount ? formatCurrency(locale, line.amount) : "",
                  name: line.name ?? "",
                })}
              </Link>
            ) : (
              t(`lines.${line.key}`, {
                count: line.count ?? 0,
                amount: line.amount ? formatCurrency(locale, line.amount) : "",
                  name: line.name ?? "",
              })
            )}
            {named && named.length > 0 && (
              <>
                {" "}
                <NameList locale={locale} names={named} />
                {more > 0 && <> {t("andMore", { count: more })}</>}
              </>
            )}
            {line.branches && (
              <>
                {" "}
                <NameList locale={locale} names={line.branches.map((b) => names.get(b) ?? b)} />
              </>
            )}
          </li>
        );
      })}
    </ul>
  );
}
