import { getTranslations, setRequestLocale } from "next-intl/server";
import { vatByBranch, type Answer, type Queue } from "../../../src/api/queue";
import { apiGet, requireUser } from "../../../src/api/server";
import type { Branch } from "../../../src/api/uploads";
import { ErrorMessage } from "../../../src/components/ErrorMessage";
import { AnswerRow, DateQuestion, OtherQuestion, ProductCard, VatQuestion } from "../../../src/components/Questions";
import { formatNumber } from "../../../src/format";
import { localeOf } from "../../../src/locale";

// Everything waiting on a person, named and counted (RANIA-MEETING), and every answer on
// record with who gave it. Files first: they hold money out of branch totals; product
// questions only keep lines out of product figures (D-031's order).
export default async function Questions({ params }: { params: Promise<{ locale: string }> }) {
  const { locale: tag } = await params;
  setRequestLocale(tag);
  const user = await requireUser();
  const locale = localeOf(tag);
  const t = await getTranslations("questions");
  const errors = await getTranslations("errors");
  const [queue, answers, branches] = await Promise.all([
    apiGet<Queue>("/queue"),
    apiGet<Answer[]>("/resolutions"),
    apiGet<Branch[]>("/branches"),
  ]);
  const names = Object.fromEntries((branches.ok ? branches.data : []).map((b) => [b.code, b.name]));
  const canAnswer = user.role === "resolver";

  if (!queue.ok) {
    return (
      <main className="page">
        <h1>{t("title")}</h1>
        <ErrorMessage error={queue.error} />
      </main>
    );
  }
  const q = queue.data;
  const vat = vatByBranch(q.other);
  const dates = q.other.filter((o) => o.code === "FILE_DATE_FORMAT_CHANGED" && o.answerable);
  const rest = q.other.filter((o) => !o.answerable);
  const fileQuestions = vat.length + dates.length + rest.length;

  return (
    <main className="page">
      <div className="page-head">
        <h1>{t("title")}</h1>
        {!canAnswer && <p className="muted">{errors("AUTH_FORBIDDEN")}</p>}
        <nav className="jump" aria-label={t("jump")}>
          {fileQuestions > 0 && <a href="#files">{t("filesTitle")}</a>}
          {q.products.length > 0 && <a href="#products">{t("productsTitle")}</a>}
          <a href="#answers">{t("answersTitle")}</a>
        </nav>
      </div>

      <dl className="figures summary">
        <div className={fileQuestions > 0 ? "held" : "counted"}>
          <dt>{t("fileQuestions")}</dt>
          <dd className="amount">{formatNumber(locale, fileQuestions)}</dd>
        </div>
        <div className={q.counts.product_questions > 0 ? "held" : "counted"}>
          <dt>{t("productQuestions")}</dt>
          <dd className="amount">{formatNumber(locale, q.counts.product_questions)}</dd>
        </div>
        <div>
          <dt>{t("productLines")}</dt>
          <dd className="amount">{formatNumber(locale, q.counts.product_rows)}</dd>
        </div>
      </dl>

      {fileQuestions + q.products.length === 0 && <p className="notice">{t("none")}</p>}

      {fileQuestions > 0 && (
        <section id="files">
          <h2>{t("filesTitle")}</h2>
          <p className="muted">{t("filesHint")}</p>
          <ul className="questions">
            {vat.map((v) => (
              <VatQuestion key={v.branch} {...v} names={names} canAnswer={canAnswer} />
            ))}
            {dates.map((d) => (
              <DateQuestion key={d.upload_id} question={d} canAnswer={canAnswer} />
            ))}
            {rest.map((o, i) => (
              <OtherQuestion key={`${o.upload_id}-${o.code}-${i}`} question={o} names={names} />
            ))}
          </ul>
        </section>
      )}

      {q.products.length > 0 && (
        <section id="products">
          <h2>{t("productsTitle")}</h2>
          <p className="muted">{t("productsHint")}</p>
          <ul className="questions">
            {q.products.map((p) => (
              <ProductCard key={`${p.spelling}|${p.product_code}|${p.code}`} question={p} names={names} canAnswer={canAnswer} />
            ))}
          </ul>
        </section>
      )}

      <section id="answers">
        <h2>{t("answersTitle")}</h2>
        {answers.ok && answers.data.length === 0 && <p className="muted">{t("noAnswers")}</p>}
        {answers.ok && answers.data.length > 0 && (
          <div className="table-wrap">
            <table className="table answers">
              <thead>
                <tr>
                  <th scope="col">{t("colAnswer")}</th>
                  <th scope="col">{t("colBy")}</th>
                  <th scope="col" className="number">{t("colSettled")}</th>
                  <th scope="col">{t("colState")}</th>
                  {canAnswer && <th scope="col"><span className="visually-hidden">{t("reverse")}</span></th>}
                </tr>
              </thead>
              <tbody>
                {answers.data.map((a) => (
                  <AnswerRow key={a.id} answer={a} names={names} canAnswer={canAnswer} />
                ))}
              </tbody>
            </table>
          </div>
        )}
        {!answers.ok && <ErrorMessage error={answers.error} />}
      </section>
    </main>
  );
}
