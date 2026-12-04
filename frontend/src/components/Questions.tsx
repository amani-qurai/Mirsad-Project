"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState, type FormEvent, type ReactNode } from "react";
import { apiSend } from "../api/client";
import type { Answer, FileQuestion, ProductQuestion } from "../api/queue";
import { percentFromRate, rateFromPercent } from "../api/queue";
import type { ApiError } from "../api/types";
import { wordContext } from "../context";
import { formatCurrency, formatDate, formatPercent } from "../format";
import { useRouter } from "../i18n/navigation";
import { localeOf } from "../locale";
import { ErrorMessage } from "./ErrorMessage";
import { NameList } from "./NameList";

type Names = Record<string, string>;

/** A product's name or spelling inside a sentence, isolated so its own direction (often
 * Latin, «Floor Rug 120x170») cannot move the sentence's punctuation around it. */
const isolate = { iso: (chunks: ReactNode) => <bdi>{chunks}</bdi> };

/** Sends one answer, then redraws the page from the API: the queue and the record are
 * always what the database says, never what this screen assumes happened. */
function useAnswer() {
  const router = useRouter();
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  async function send(path: string, body: unknown): Promise<boolean> {
    setWorking(true);
    setError(null);
    const result = await apiSend("POST", path, body);
    setWorking(false);
    if (!result.ok) {
      setError(result.error);
      return false;
    }
    router.refresh();
    return true;
  }
  return { working, error, send };
}

function Fact({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  );
}

// ── A branch's VAT ─────────────────────────────────────────────────────────────────

export function VatQuestion({ branch, rate, files, names, canAnswer }: {
  branch: string; rate: string; files: FileQuestion[]; names: Names; canAnswer: boolean;
}) {
  const t = useTranslations("questions");
  const { working, error, send } = useAnswer();
  const [typed, setTyped] = useState(percentFromRate(rate));
  const parsed = rateFromPercent(typed);
  const name = names[branch] ?? branch;

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (parsed) await send("/queue/vat/answer", { branch, rate: parsed });
  }

  return (
    <li className="card question held">
      <p className="question-text">{t("vatQuestion", { branch: name })}</p>
      <ul className="file-list">
        {files.map((f) => (
          <li key={f.upload_id}>
            <bdi>{f.file_name}</bdi>
          </li>
        ))}
      </ul>
      <p className="muted">{t("vatHint")}</p>
      {canAnswer && (
        <form className="answer-row" onSubmit={submit}>
          <label className="field inline">
            <span>{t("vatRate")}</span>
            <input
              value={typed}
              onChange={(e) => setTyped(e.currentTarget.value)}
              inputMode="decimal"
              dir="ltr"
              size={6}
              aria-invalid={parsed === null}
            />
          </label>
          <button type="submit" className="button" disabled={working || parsed === null}>
            {working ? t("working") : t("vatAnswer", { branch: name })}
          </button>
        </form>
      )}
      <ErrorMessage error={error} names={new Map(Object.entries(names))} />
    </li>
  );
}

// ── A file's changed date format ───────────────────────────────────────────────────

export function DateQuestion({ question, canAnswer }: { question: FileQuestion; canAnswer: boolean }) {
  const t = useTranslations("questions");
  const { working, error, send } = useAnswer();
  const order = (value: unknown) => (t.has(`order.${value}`) ? t(`order.${value}`) : String(value ?? ""));
  return (
    <li className="card question held">
      <p className="question-text">
        {t("dateQuestion", {
          file: question.file_name,
          current: order(question.context.current),
          previous: order(question.context.previous),
        })}
      </p>
      <p className="muted">{t("dateHint")}</p>
      {canAnswer && (
        <div className="answer-row">
          <button
            type="button"
            className="button"
            disabled={working}
            onClick={() => send("/queue/date-format/answer", { upload_id: question.upload_id })}
          >
            {working ? t("working") : t("dateAnswer")}
          </button>
        </div>
      )}
      <ErrorMessage error={error} />
    </li>
  );
}

// ── Anything else, listed so it is not lost ────────────────────────────────────────

export function OtherQuestion({ question, names }: { question: FileQuestion; names: Names }) {
  const t = useTranslations("questions");
  const errors = useTranslations("errors");
  const locale = localeOf(useLocale());
  const context = wordContext(question.context, locale, new Map(Object.entries(names)));
  return (
    <li className="card question">
      <p className="question-text">
        {errors.has(question.code) ? errors(question.code, context) : errors("INTERNAL_ERROR")}
      </p>
      <p className="muted">{t("notAnswerable")}</p>
    </li>
  );
}

// ── Is it the same product? ────────────────────────────────────────────────────────

export function ProductCard({ question, names, canAnswer }: {
  question: ProductQuestion; names: Names; canAnswer: boolean;
}) {
  const t = useTranslations("questions");
  const report = useTranslations("report");
  const locale = localeOf(useLocale());
  const { working, error, send } = useAnswer();
  const ask = { spelling: question.spelling, product_code: question.product_code };
  const [first] = question.candidates;

  return (
    <li className="card question product">
      <p className="question-text">
        {first
          ? t.rich("productQuestion", { spelling: question.spelling, name: first.name, ...isolate })
          : t.rich("productNoCandidate", { spelling: question.spelling, ...isolate })}
      </p>
      <dl className="facts">
        {question.product_code && <Fact label={t("code")}>{question.product_code}</Fact>}
        <Fact label={t("writtenAs")}>
          {question.spellings.map((s, i) => (
            <bdi key={i} className="spelling">
              {s}
            </bdi>
          ))}
        </Fact>
        <Fact label={t("branches")}>
          <span>
            <NameList locale={locale} names={question.branches.map((b) => names[b] ?? b)} />
          </span>
        </Fact>
        <Fact label={t("lines")}>{report("lines", { count: question.rows })}</Fact>
        <Fact label={t("amount")}>{formatCurrency(locale, question.amount_in_totals)}</Fact>
      </dl>
      {canAnswer && question.answerable && (
        <div className="answer-row">
          {question.candidates.map((c) => (
            <button
              key={c.product_id}
              type="button"
              className="button"
              disabled={working}
              onClick={() => send("/queue/products/answer", { ...ask, product_id: c.product_id })}
            >
              {t.rich("yesSame", { name: c.name, ...isolate })}
            </button>
          ))}
          <button
            type="button"
            className="button secondary"
            disabled={working}
            onClick={() => send("/queue/products/answer", { ...ask, new_product: true })}
          >
            {t("newProduct")}
          </button>
        </div>
      )}
      <ErrorMessage error={error} />
    </li>
  );
}

// ── The record: who decided what, and when ─────────────────────────────────────────

export function AnswerRow({ answer, names, canAnswer }: { answer: Answer; names: Names; canAnswer: boolean }) {
  const t = useTranslations("questions");
  const report = useTranslations("report");
  const locale = localeOf(useLocale());
  const { working, error, send } = useAnswer();
  const [confirming, setConfirming] = useState(false);
  const reversed = answer.reversed_at !== null;

  let what: ReactNode;
  if (answer.kind === "vat") {
    what = t("answerVat", {
      branch: names[answer.branch ?? ""] ?? answer.branch ?? "",
      rate: formatPercent(locale, answer.vat_rate ?? "0"),
    });
  } else if (answer.kind === "date_format") {
    what = t.rich("answerDate", { file: answer.file_name ?? "", ...isolate });
  } else if (answer.created_product) {
    what = t.rich("answerNewProduct", { spelling: answer.spelling ?? "", ...isolate });
  } else {
    what = t.rich("answerProduct", { spelling: answer.spelling ?? "", name: answer.product_name ?? "", ...isolate });
  }

  return (
    <tr className={reversed ? "reversed" : undefined}>
      <td>{what}</td>
      <td>
        {answer.decided_by_name ?? answer.decided_by}
        <div className="muted small">{formatDate(locale, answer.decided_at)}</div>
      </td>
      <td className="number">
        {answer.rows_settled > 0 && <div>{report("lines", { count: answer.rows_settled })}</div>}
        {answer.files_settled > 0 && <div>{t("filesCount", { count: answer.files_settled })}</div>}
      </td>
      <td>
        {reversed ? (
          <span className="badge">
            {t("reversedBy", {
              name: answer.reversed_by_name ?? answer.reversed_by ?? "",
              date: formatDate(locale, answer.reversed_at!),
            })}
          </span>
        ) : (
          <span className="badge clean">{t("inForce")}</span>
        )}
      </td>
      {canAnswer && (
        <td>
          {!reversed && !confirming && (
            <button type="button" className="link-button" onClick={() => setConfirming(true)}>
              {t("reverse")}
            </button>
          )}
          {!reversed && confirming && (
            <div className="confirm">
              <span>{t("reverseConfirm")}</span>
              <button
                type="button"
                className="button danger"
                disabled={working}
                onClick={async () => {
                  if (await send(`/resolutions/${answer.id}/reverse`, {})) setConfirming(false);
                }}
              >
                {working ? t("working") : t("reverseYes")}
              </button>
              <button type="button" className="link-button" onClick={() => setConfirming(false)}>
                {t("cancel")}
              </button>
            </div>
          )}
          <ErrorMessage error={error} />
        </td>
      )}
    </tr>
  );
}
