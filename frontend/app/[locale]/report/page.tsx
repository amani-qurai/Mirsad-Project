import { getTranslations, setRequestLocale } from "next-intl/server";
import type { Weeks } from "../../../src/api/reports";
import { apiGet, requireUser } from "../../../src/api/server";
import type { Branch } from "../../../src/api/uploads";
import { ErrorMessage } from "../../../src/components/ErrorMessage";
import { formatDate, formatNumber } from "../../../src/format";
import { Link } from "../../../src/i18n/navigation";
import { localeOf } from "../../../src/locale";

// Every week files have arrived for, newest first, and the files whose name gave no week.
export default async function ReportWeeks({ params }: { params: Promise<{ locale: string }> }) {
  const { locale: tag } = await params;
  setRequestLocale(tag);
  await requireUser();
  const locale = localeOf(tag);
  const t = await getTranslations("report");
  const [found, branches] = await Promise.all([apiGet<Weeks>("/reports/weeks"), apiGet<Branch[]>("/branches")]);
  const names = new Map((branches.ok ? branches.data : []).map((b) => [b.code, b.name]));

  return (
    <main className="page">
      <div className="page-head">
        <h1>{t("title")}</h1>
      </div>
      {!found.ok && <ErrorMessage error={found.error} />}
      {found.ok && found.data.weeks.length === 0 && <p>{t("noWeeks")}</p>}
      {found.ok && found.data.weeks.length > 0 && (
        <div className="table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th scope="col">{t("week")}</th>
              <th scope="col" className="number">{t("files")}</th>
              <th scope="col" className="number">{t("branches")}</th>
            </tr>
          </thead>
          <tbody>
            {found.data.weeks.map((w) => (
              <tr key={w.start}>
                <td>
                  <Link href={`/report/${w.start}`}>
                    {t("weekOf", {
                      start: formatDate(locale, w.start),
                      end: formatDate(locale, w.end ?? w.start),
                    })}
                  </Link>
                </td>
                <td className="number">{formatNumber(locale, w.files)}</td>
                <td className="number">{formatNumber(locale, w.branches)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      )}
      {found.ok && found.data.undated.length > 0 && (
        <section className="section">
          <h2>{t("undatedTitle")}</h2>
          <p className="muted">{t("undatedHint")}</p>
          <ul className="undated">
            {found.data.undated.map((u) => (
              <li key={u.upload_id}>
                <bdi>{u.file_name}</bdi> · {names.get(u.branch) ?? u.branch} · {formatDate(locale, u.received_at)}
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}
