"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { apiSend } from "../api/client";
import type { ApiError } from "../api/types";
import type { Branch, Upload } from "../api/uploads";
import { finished, readUntilDone } from "../api/uploads";
import { formatCurrency, formatDate, formatNumber } from "../format";
import { localeOf } from "../locale";
import { wordContext } from "../context";
import { ErrorMessage } from "./ErrorMessage";

type Sent =
  | { name: string; state: "sending" }
  | { name: string; state: "refused"; error: ApiError }
  | { name: string; state: "reading"; id: number }
  | { name: string; state: "done"; upload: Upload }
  | { name: string; state: "still-reading"; id: number };

// Files are sent one at a time, in the order chosen; the server reads them one at a time
// too (D-026). Each line says what happened to its file, including a refusal.
export function UploadForm({ branches }: { branches: Branch[] }) {
  const t = useTranslations("upload");
  const [sent, setSent] = useState<Sent[]>([]);
  const [working, setWorking] = useState(false);
  const [chosen, setChosen] = useState<string[]>([]);

  function update(index: number, value: Sent) {
    setSent((all) => all.map((item, i) => (i === index ? value : item)));
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const element = event.currentTarget; // React clears currentTarget once the handler awaits
    const form = new FormData(element);
    const branch = String(form.get("branch") ?? "");
    const files = form.getAll("files").filter((f): f is File => f instanceof File && f.name !== "");
    if (files.length === 0) return;
    setWorking(true);
    const start = sent.length;
    setSent((all) => [...all, ...files.map((f) => ({ name: f.name, state: "sending" as const }))]);
    for (const [offset, file] of files.entries()) {
      const index = start + offset;
      const body = new FormData();
      body.append("file", file, file.name);
      if (branch) body.append("branch", branch);
      const result = await apiSend<{ id: number }>("POST", "/uploads", body);
      if (!result.ok) {
        update(index, { name: file.name, state: "refused", error: result.error });
        continue;
      }
      update(index, { name: file.name, state: "reading", id: result.data.id });
      const upload = await readUntilDone(result.data.id);
      update(
        index,
        upload ? { name: file.name, state: "done", upload } : { name: file.name, state: "still-reading", id: result.data.id },
      );
    }
    setWorking(false);
    element.reset();
    setChosen([]);
  }

  return (
    <>
      <form className="card form" onSubmit={submit}>
        <label className="field">
          <span>{t("branch")}</span>
          <select name="branch" defaultValue="">
            <option value="">{t("branchFromName")}</option>
            {branches.map((b) => (
              <option key={b.code} value={b.code}>
                {b.name}
              </option>
            ))}
          </select>
          <small className="muted">{t("branchHint")}</small>
        </label>
        {/* The browser's own file button is worded in the browser's language, not the
            page's; this one is ours, and the input stays in the form, focusable. */}
        <div className="field">
          <span>{t("files")}</span>
          <label className="picker">
            <input
              name="files"
              type="file"
              multiple
              required
              accept=".csv,.txt,.xlsx,.xls,.docx"
              className="visually-hidden"
              onChange={(e) => setChosen(Array.from(e.currentTarget.files ?? []).map((f) => f.name))}
            />
            <span className="button secondary">{t("choose")}</span>
            <span className="muted">{chosen.length === 0 ? t("noneChosen") : t("chosen", { count: chosen.length })}</span>
          </label>
          {chosen.length > 0 && (
            <ul className="chosen">
              {chosen.map((name, i) => (
                <li key={i}>
                  <bdi>{name}</bdi>
                </li>
              ))}
            </ul>
          )}
        </div>
        <button type="submit" className="button" disabled={working}>
          {working ? t("sending") : t("submit")}
        </button>
      </form>
      {sent.length > 0 && (
        <ul className="sent" aria-live="polite">
          {sent.map((item, i) => (
            <li key={i} className="card">
              <SentFile item={item} names={new Map(branches.map((b) => [b.code, b.name]))} />
            </li>
          ))}
        </ul>
      )}
    </>
  );
}

function SentFile({ item, names }: { item: Sent; names: Map<string, string> }) {
  const t = useTranslations("upload");
  return (
    <>
      <p className="file-name">
        <bdi>{item.name}</bdi>
      </p>
      {item.state === "sending" && <p className="muted">{t("sending")}</p>}
      {item.state === "refused" && <ErrorMessage error={item.error} names={names} />}
      {item.state === "reading" && <p className="muted">{t("reading")}</p>}
      {item.state === "still-reading" && <p className="muted">{t("stillReading")}</p>}
      {item.state === "done" && <Outcome upload={item.upload} names={names} />}
    </>
  );
}

function Outcome({ upload, names }: { upload: Upload; names: Map<string, string> }) {
  const t = useTranslations("upload");
  const report = useTranslations("report");
  const errors = useTranslations("errors");
  const locale = localeOf(useLocale());
  if (upload.status === "failed") return <p className="error">{t("failed")}</p>;
  const findings = upload.file_findings.filter((f) => f.current);
  return (
    <>
      {upload.period.start && (
        <p className="muted">{t("week", { start: formatDate(locale, upload.period.start) })}</p>
      )}
      {upload.unverified && (
        <p className="finding unverified">{report("unverifiedFile", { branch: names.get(upload.branch) ?? upload.branch })}</p>
      )}
      {findings.map((f, i) => (
        <p key={i} className={`finding ${f.severity}`}>
          {errors.has(f.code) ? errors(f.code, wordContext(f.context, locale, names)) : errors("INTERNAL_ERROR")}
        </p>
      ))}
      {upload.duplicate_of === null && (
        <dl className="figures">
          <div>
            <dt>{t("rowsIn")}</dt>
            <dd>{formatNumber(locale, upload.rows.rows_in)}</dd>
          </div>
          <div>
            <dt>{t("rowsInTotals")}</dt>
            <dd>{formatNumber(locale, upload.rows.rows_in_totals)}</dd>
          </div>
          <div className={upload.rows.rows_held > 0 ? "held" : undefined}>
            <dt>{t("rowsHeld")}</dt>
            <dd>{formatNumber(locale, upload.rows.rows_held)}</dd>
          </div>
          <div className={upload.rows.rows_rejected > 0 ? "rejected" : undefined}>
            <dt>{t("rowsRejected")}</dt>
            <dd>{formatNumber(locale, upload.rows.rows_rejected)}</dd>
          </div>
          <div>
            <dt>{t("totalAmount")}</dt>
            <dd>{formatCurrency(locale, upload.total_amount)}</dd>
          </div>
        </dl>
      )}
      {finished(upload) && upload.rows.rows_held + upload.rows.rows_rejected > 0 && (
        <p className="muted">{t("seeReport")}</p>
      )}
    </>
  );
}
