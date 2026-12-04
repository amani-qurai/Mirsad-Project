import { getTranslations, setRequestLocale } from "next-intl/server";
import { inForceFirst, type Closure } from "../../../src/api/closures";
import { apiGet, requireUser } from "../../../src/api/server";
import type { Branch } from "../../../src/api/uploads";
import { AddClosure, WithdrawClosure } from "../../../src/components/Closures";
import { ErrorMessage } from "../../../src/components/ErrorMessage";
import { formatDate } from "../../../src/format";
import { localeOf } from "../../../src/locale";

// Holidays and closures: added when they become known, weeks later if need be, and every
// comparison over those days redraws at once (M-031, D-040). Nothing is deleted: a closure
// taken back stays listed, with who took it back and when.
export default async function Closures({ params }: { params: Promise<{ locale: string }> }) {
  const { locale: tag } = await params;
  setRequestLocale(tag);
  await requireUser();
  const locale = localeOf(tag);
  const t = await getTranslations("closures");
  const [found, branches] = await Promise.all([apiGet<Closure[]>("/closures"), apiGet<Branch[]>("/branches")]);
  const names = Object.fromEntries((branches.ok ? branches.data : []).map((b) => [b.code, b.name]));
  const day = (value: string) => formatDate(locale, value);

  return (
    <main className="page">
      <div className="page-head">
        <h1>{t("title")}</h1>
        <p className="muted">{t("hint")}</p>
      </div>

      <AddClosure names={names} />

      <section aria-labelledby="record-title" className="section">
        <h2 id="record-title">{t("recordTitle")}</h2>
        {!found.ok && <ErrorMessage error={found.error} />}
        {found.ok && found.data.length === 0 && <p className="muted">{t("none")}</p>}
        {found.ok && found.data.length > 0 && (
          <div className="table-wrap">
            <table className="table closures">
              <thead>
                <tr>
                  <th scope="col">{t("colWhat")}</th>
                  <th scope="col">{t("colWhere")}</th>
                  <th scope="col">{t("colDays")}</th>
                  <th scope="col">{t("colBy")}</th>
                  <th scope="col">{t("colState")}</th>
                </tr>
              </thead>
              <tbody>
                {inForceFirst(found.data).map((c) => (
                  <tr key={c.id} className={c.withdrawn_at ? "reversed" : undefined}>
                    <td>
                      <bdi>{c.name}</bdi>
                      <div>
                        <span className={`badge ${c.kind === "closure" ? "held" : ""}`}>{t(`kinds.${c.kind}`)}</span>
                      </div>
                    </td>
                    <td>{c.branch === null ? t("everyBranch") : (names[c.branch] ?? c.branch)}</td>
                    <td>
                      {c.starts_on === c.ends_on ? day(c.starts_on) : t("span", { start: day(c.starts_on), end: day(c.ends_on) })}
                      {c.every_year && <div className="muted small">{t("everyYearShort")}</div>}
                    </td>
                    <td>
                      {c.created_by === null ? t("fromClient") : <bdi>{c.created_by_name ?? c.created_by}</bdi>}
                      <div className="muted small">{day(c.created_at)}</div>
                    </td>
                    <td>
                      {c.withdrawn_at ? (
                        <span className="badge">
                          {t("withdrawnBy", { name: c.withdrawn_by_name ?? c.withdrawn_by ?? "", date: day(c.withdrawn_at) })}
                        </span>
                      ) : (
                        <>
                          <span className="badge clean">{t("inForce")}</span>
                          <div>
                            <WithdrawClosure id={c.id} />
                          </div>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}
