import { getTranslations, setRequestLocale } from "next-intl/server";
import { notFound } from "next/navigation";
import { missingFromTotal, type Week, type WeekFile } from "../../../../src/api/reports";
import { apiGet, requireUser } from "../../../../src/api/server";
import type { Branch } from "../../../../src/api/uploads";
import { ErrorMessage } from "../../../../src/components/ErrorMessage";
import { NameList } from "../../../../src/components/NameList";
import { wordContext } from "../../../../src/context";
import { formatCurrency, formatDate, formatNumber } from "../../../../src/format";
import { Link } from "../../../../src/i18n/navigation";
import { localeOf, type Locale } from "../../../../src/locale";

type Props = { params: Promise<{ locale: string; start: string }> };
type T = Awaited<ReturnType<typeof getTranslations>>;

// One week: what is in the totals, what is missing from them and why, and every file in
// the order to open it (D-031). Held money is counted out loud, never folded into a total.
export default async function ReportWeek({ params }: Props) {
  const { locale: tag, start } = await params;
  setRequestLocale(tag);
  await requireUser();
  if (!/^\d{4}-\d{2}-\d{2}$/.test(start)) notFound();
  const locale = localeOf(tag);
  const t = await getTranslations("report");
  const reasons = await getTranslations("reasons");
  const errors = await getTranslations("errors");
  const [found, branches] = await Promise.all([apiGet<Week>(`/reports/weeks/${start}`), apiGet<Branch[]>("/branches")]);
  const names = new Map((branches.ok ? branches.data : []).map((b) => [b.code, b.name]));
  const branchName = (code: string) => names.get(code) ?? code;

  if (!found.ok) {
    return (
      <main className="page">
        <Link href="/report" className="back">
          {t("allWeeks")}
        </Link>
        <ErrorMessage error={found.error} />
      </main>
    );
  }
  const week = found.data;
  const money = (value: string) => formatCurrency(locale, value);

  return (
    <main className="page">
      <div className="page-head">
        <Link href="/report" className="back">
          {t("allWeeks")}
        </Link>
        <h1>{t("weekOf", { start: formatDate(locale, week.week.start), end: formatDate(locale, week.week.end) })}</h1>
      </div>

      <dl className="figures summary">
        <div className="counted">
          <dt>{t("inTotals")}</dt>
          <dd className="amount">{money(week.worth.in_totals)}</dd>
          <dd className="muted">{t("lines", { count: week.rows.rows_in_totals })}</dd>
        </div>
        <div className={week.rows.rows_held_from_totals > 0 ? "held" : undefined}>
          <dt>{t("heldFromTotals")}</dt>
          <dd className="amount">{money(week.worth.held_from_totals)}</dd>
          <dd className="muted">{t("lines", { count: week.rows.rows_held_from_totals })}</dd>
        </div>
        <div className={week.rows.rows_rejected > 0 ? "rejected" : undefined}>
          <dt>{t("rejected")}</dt>
          <dd className="amount">{money(week.worth.rejected)}</dd>
          <dd className="muted">{t("lines", { count: week.rows.rows_rejected })}</dd>
        </div>
        <div>
          <dt>{t("outsideProducts")}</dt>
          <dd className="amount">{money(week.worth.outside_product_figures)}</dd>
        </div>
        {week.unverified.branches.length > 0 && (
          <div className="unverified">
            <dt>
              {t("unverifiedFigure")} · <NameList locale={locale} names={week.unverified.branches.map(branchName)} />
            </dt>
            <dd className="amount">{money(week.unverified.in_totals)}</dd>
            <dd className="muted">{t("unverifiedNote")}</dd>
          </div>
        )}
      </dl>

      <p className={week.branches_missing.length > 0 ? "notice held" : "notice"}>
        {week.branches_missing.length > 0 ? (
          <>
            {t("missingBranches")} <NameList locale={locale} names={week.branches_missing.map(branchName)} />
          </>
        ) : (
          t("allBranchesSent")
        )}
      </p>

      <h2>{t("openFirst")}</h2>
      <ol className="files">
        {week.files.map((file) => (
          <FileCard
            key={file.upload_id}
            file={file}
            locale={locale}
            names={names}
            t={t}
            reasons={reasons}
            errors={errors}
          />
        ))}
      </ol>

      <h2>{t("reasonsTitle")}</h2>
      <div className="table-wrap">
      <table className="table">
        <thead>
          <tr>
            <th scope="col">{t("reason")}</th>
            <th scope="col">{t("outcome")}</th>
            <th scope="col" className="number">{t("linesHeader")}</th>
            <th scope="col" className="number">{t("files")}</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(week.codes).map(([code, c]) => (
            <tr key={code} className={c.informational ? "informational" : undefined}>
              <td>{reasons.has(code) ? reasons(code) : code}</td>
              <td>
                <span className={`badge ${c.informational ? "" : c.severity}`}>
                  {c.informational ? t("informational") : t(`severity.${c.severity}`)}
                </span>
              </td>
              {/* A finding about the whole file has no lines of its own. */}
              <td className="number">{c.rows > 0 ? formatNumber(locale, c.rows) : "—"}</td>
              <td className="number">{formatNumber(locale, c.files)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      </div>
    </main>
  );
}

function FileCard({ file, locale, names, t, reasons, errors }: {
  file: WeekFile; locale: Locale; names: Map<string, string>; t: T; reasons: T; errors: T;
}) {
  const missing = missingFromTotal(file);
  const codes = Object.entries(file.row_codes);
  return (
    <li className={`card file ${file.attention}`}>
      <div className="file-head">
        <span className={`badge ${file.attention}`}>{t(`attention.${file.attention}`)}</span>
        {file.unverified && <span className="badge unverified">{t("unverifiedBadge")}</span>}
        <strong>{names.get(file.branch) ?? file.branch}</strong>
        <bdi className="muted">{file.file_name}</bdi>
      </div>
      {file.unverified && (
        <p className="finding unverified">{t("unverifiedFile", { branch: names.get(file.branch) ?? file.branch })}</p>
      )}
      {file.status === "failed" && <p className="finding rejected">{t("failed")}</p>}
      {(file.status === "received" || file.status === "processing") && <p className="muted">{t("waiting")}</p>}
      {file.file_findings.map((f, i) => (
        <p key={i} className={`finding ${f.severity}`}>
          {errors.has(f.code) ? errors(f.code, wordContext(f.context, locale, names)) : errors("INTERNAL_ERROR")}
        </p>
      ))}
      {file.status === "read" && file.duplicate_of === null && (missing !== "0.00" || file.rows.rows_needing_a_look > 0) && (
        <p className="file-line">
          {missing !== "0.00" && (
            <span className="chip missing">{t("missingMoney", { amount: formatCurrency(locale, missing) })}</span>
          )}
          {file.rows.rows_needing_a_look > 0 && (
            <span className="chip">{t("needLook", { count: file.rows.rows_needing_a_look })}</span>
          )}
        </p>
      )}
      {codes.length > 0 && (
        <ul className="codes">
          {codes.map(([code, c]) => (
            <li key={code}>
              <span className={`badge ${c.severity}`}>{t(`severity.${c.severity}`)}</span>
              <span>{reasons.has(code) ? reasons(code) : code}</span>
              <span className="count">{t("lines", { count: c.rows })}</span>
            </li>
          ))}
        </ul>
      )}
      {file.dates_inferred_rows > 0 && <p className="muted inferred">{t("datesInferred", { count: file.dates_inferred_rows })}</p>}
    </li>
  );
}
