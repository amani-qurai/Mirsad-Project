import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { Fragment } from "react";
import {
  PARTS, isDay, isPart, labelledCells, weekPoint,
  type BranchFigure, type BranchWeeks, type FigureLines, type Figures, type Part,
} from "../../../../src/api/aggregates";
import { apiGet, requireUser } from "../../../../src/api/server";
import type { Branch } from "../../../../src/api/uploads";
import { Chart } from "../../../../src/components/Chart";
import { ErrorMessage } from "../../../../src/components/ErrorMessage";
import { formatCurrency, formatDate, formatNumber, formatShortDate } from "../../../../src/format";
import { Link } from "../../../../src/i18n/navigation";
import { localeOf } from "../../../../src/locale";

type Props = {
  params: Promise<{ locale: string; branch: string }>;
  searchParams: Promise<{ start?: string; end?: string; part?: string; page?: string }>;
};

// A branch's figure, opened to the lines it came from (M-021, AC-5, D-037): "when the
// owner asks why a number looks wrong, we can show her the line it came from". Each part
// of the figure (what is counted, and each thing missing from it) lists its lines, with
// the file, the line number, the cells as they arrived, and why the line is where it is.
export default async function FigureLinesPage({ params, searchParams }: Props) {
  const { locale: tag, branch } = await params;
  setRequestLocale(tag);
  await requireUser();
  const asked = await searchParams;
  if (!/^[a-z]+$/.test(branch) || !isDay(asked.start) || !isDay(asked.end)) notFound();
  const locale = localeOf(tag);
  const t = await getTranslations("figure");
  const board = await getTranslations("dashboard");
  const reasons = await getTranslations("reasons");
  const report = await getTranslations("report");
  const range = { start: asked.start, end: asked.end };
  const part: Part = isPart(asked.part) ? asked.part : "total";
  const page = /^[1-9]\d*$/.test(asked.page ?? "") ? Number(asked.page) : 1;
  const query = `start=${range.start}&end=${range.end}`;

  const [found, figures, branches, weeks] = await Promise.all([
    apiGet<FigureLines>(`/aggregates/branches/${branch}/lines?${query}&part=${part}&page=${page}`),
    apiGet<Figures>(`/aggregates/branches?${query}`),
    apiGet<Branch[]>("/branches"),
    apiGet<BranchWeeks>(`/aggregates/branches/${branch}/weeks?${query}`),
  ]);
  const names = new Map((branches.ok ? branches.data : []).map((b) => [b.code, b.name]));
  const name = names.get(branch) ?? branch;
  const figure = figures.ok ? figures.data.branches.find((b) => b.branch === branch) : undefined;
  const money = (value: string) => formatCurrency(locale, value);
  const here = (p: Part, n = 1) => ({ pathname: `/dashboard/${branch}`, query: { ...range, part: p, page: String(n) } });

  return (
    <main className="page lines-page">
      <div className="page-head">
        <Link href={{ pathname: "/dashboard", query: range }} className="back">
          {t("back")}
        </Link>
        <h1>{name}</h1>
        <p className="muted">{board("period", { start: formatDate(locale, range.start), end: formatDate(locale, range.end) })}</p>
      </div>

      {weeks.ok && weeks.data.weeks.length > 1 && (
        <section aria-labelledby="weeks-title" className="weeks-chart">
          <h2 id="weeks-title">{board("chart.weeksTitle")}</h2>
          {weeks.data.weeks.every((w) => weekPoint(w).value === null) ? (
            <p className="notice held">{board("chart.noWholeWeek")}</p>
          ) : (
            <>
              <Chart
                kind="line"
                name={board("chart.sales")}
                summary={board("chart.lineSummary", { branch: name, count: weeks.data.weeks.length })}
                points={weeks.data.weeks.map((w) => {
                  const p = weekPoint(w);
                  return {
                    label: formatShortDate(locale, w.start),
                    value: p.value,
                    flag: p.flag,
                    note: p.notes.map((n) => board(`chart.week.${n}`, { count: w.closed_days })).join(" · "),
                  };
                })}
              />
              <p className="muted small chart-key">
                <span className="key unfair" /> {board("chart.keyUnfair")} <span className="key incomplete" />{" "}
                {board("chart.keyIncomplete")}
              </p>
            </>
          )}
        </section>
      )}

      {figure && (
        <nav className="parts" aria-label={t("parts")}>
          {PARTS.map((p) => {
            const { rows, amount, unknown } = partOf(figure, p);
            return (
              <Link key={p} href={here(p)} className={`part ${p}${p === part ? " chosen-part" : ""}`}
                aria-current={p === part ? "page" : undefined}>
                <span>{t(`part.${p}`)}</span>
                {/* A sum of lines whose amounts could not be read is not ₪0.00: it is unknown. */}
                <strong>{rows > 0 && unknown === rows ? t("unknownAmount") : money(amount)}</strong>
                <small>{report("lines", { count: rows })}</small>
              </Link>
            );
          })}
        </nav>
      )}

      {!found.ok && <ErrorMessage error={found.error} names={names} />}
      {found.ok && (
        <>
          <p className="notice">
            {found.data.rows > 0 && found.data.rows_amount_unknown === found.data.rows ? (
              t("summaryNoAmount", { count: found.data.rows })
            ) : (
              <>
                {t(`summary.${part}`, { count: found.data.rows, amount: money(found.data.amount) })}
                {found.data.rows_amount_unknown > 0 && <> {t("amountUnknown", { count: found.data.rows_amount_unknown })}</>}
              </>
            )}
          </p>
          {found.data.lines.length === 0 ? (
            <p className="muted">{t("none")}</p>
          ) : (
            <div className="table-wrap">
              <table className="table figure-lines">
                <thead>
                  <tr>
                    <th scope="col">{t("colWhere")}</th>
                    <th scope="col">{t("colDate")}</th>
                    <th scope="col" className="number">{t("colAmount")}</th>
                    <th scope="col">{t("colWhy")}</th>
                  </tr>
                </thead>
                <tbody>
                  {found.data.lines.map((l) => (
                    <Fragment key={`${l.upload_id}-${l.line}`}>
                    <tr className="line-main">
                      <td>
                        <bdi className="file-name">{l.file_name}</bdi>
                        <div className="muted small">{t("lineNumber", { line: l.line })}</div>
                        {l.unverified && <span className="badge unverified">{report("unverifiedBadge")}</span>}
                      </td>
                      <td>{l.sale_date ? formatDate(locale, l.sale_date) : <span className="muted">{t("noDate")}</span>}</td>
                      <td className="number">{l.amount === null ? <span className="muted">{t("noAmount")}</span> : money(l.amount)}</td>
                      <td>
                        {l.findings.length === 0 ? (
                          <span className="badge clean">{t("clean")}</span>
                        ) : (
                          <ul className="why">
                            {l.findings.map((f, i) => (
                              <li key={i}>
                                <span className={`badge ${f.severity}`}>{reasons.has(f.code) ? reasons(f.code) : f.code}</span>
                                {f.whole_file && <span className="muted small"> {t("wholeFile")}</span>}
                              </li>
                            ))}
                          </ul>
                        )}
                      </td>
                    </tr>
                    {/* The line exactly as it arrived, under it at full width (NN-7). */}
                    <tr className="line-raw">
                      <td colSpan={4}>
                        <span className="visually-hidden">{t("colAsArrived")}</span>
                        <dl className="cells">
                          {labelledCells(l.header, l.cells).map((c, i) => (
                            <div key={i}>
                              <dt>
                                <bdi>{c.name}</bdi>
                              </dt>
                              <dd>
                                <bdi>{c.value}</bdi>
                              </dd>
                            </div>
                          ))}
                        </dl>
                      </td>
                    </tr>
                    </Fragment>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {found.data.pages > 1 && (
            <nav className="pager" aria-label={t("pages")}>
              {page > 1 && <Link href={here(part, page - 1)}>{t("previous")}</Link>}
              <span>{t("pageOf", { page: formatNumber(locale, page), pages: formatNumber(locale, found.data.pages) })}</span>
              {page < found.data.pages && <Link href={here(part, page + 1)}>{t("next")}</Link>}
            </nav>
          )}
        </>
      )}
    </main>
  );
}

function partOf(figure: BranchFigure, part: Part): { rows: number; amount: string; unknown: number } {
  const c = figure.current.completeness;
  if (part === "total") return { rows: figure.current.rows, amount: figure.current.total, unknown: 0 };
  if (part === "outside_product") return { ...c.outside_product, unknown: 0 };
  if (part === "held") return { ...c.held, unknown: 0 };
  return { ...c.rejected, unknown: c.rejected.rows_amount_unknown };
}
