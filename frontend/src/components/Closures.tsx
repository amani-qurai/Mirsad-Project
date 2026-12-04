"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { apiSend } from "../api/client";
import { closureFrom } from "../api/closures";
import type { ApiError } from "../api/types";
import { useRouter } from "../i18n/navigation";
import { ErrorMessage } from "./ErrorMessage";

type Names = Record<string, string>;

/** Adds a holiday or closure, then redraws the page from the API: the record, and every
 * figure over those days, are what the database says (M-031). */
export function AddClosure({ names }: { names: Names }) {
  const t = useTranslations("closures");
  const router = useRouter();
  const [form, setForm] = useState({ branch: "", starts_on: "", ends_on: "", kind: "closure", name: "", every_year: false });
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [added, setAdded] = useState(false);
  const checked = closureFrom(form);
  const set = (key: keyof typeof form) => (value: string | boolean) => {
    setAdded(false);
    setForm((f) => ({ ...f, [key]: value }));
  };

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!checked.ok) return;
    setWorking(true);
    setError(null);
    const result = await apiSend("POST", "/closures", checked.value);
    setWorking(false);
    if (!result.ok) {
      setError(result.error);
      return;
    }
    setAdded(true);
    setForm((f) => ({ ...f, starts_on: "", ends_on: "", name: "", every_year: false }));
    router.refresh();
  }

  return (
    <form className="card closure-form" onSubmit={submit}>
      <h2>{t("addTitle")}</h2>
      <p className="muted">{t("addHint")}</p>
      <div className="closure-fields">
        <label className="field">
          <span>{t("branch")}</span>
          <select value={form.branch} onChange={(e) => set("branch")(e.currentTarget.value)}>
            <option value="">{t("everyBranch")}</option>
            {Object.entries(names).map(([code, name]) => (
              <option key={code} value={code}>
                {name}
              </option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>{t("kind")}</span>
          <select value={form.kind} onChange={(e) => set("kind")(e.currentTarget.value)}>
            <option value="closure">{t("kinds.closure")}</option>
            <option value="holiday">{t("kinds.holiday")}</option>
          </select>
        </label>
        <label className="field">
          <span>{t("from")}</span>
          <input type="date" dir="ltr" value={form.starts_on} onChange={(e) => set("starts_on")(e.currentTarget.value)} required />
        </label>
        <label className="field">
          <span>{t("to")}</span>
          <input type="date" dir="ltr" value={form.ends_on} onChange={(e) => set("ends_on")(e.currentTarget.value)} required />
        </label>
        <label className="field wide">
          <span>{t("name")}</span>
          <input value={form.name} onChange={(e) => set("name")(e.currentTarget.value)} placeholder={t("namePlaceholder")} required />
        </label>
        <label className="check">
          <input type="checkbox" checked={form.every_year} onChange={(e) => set("every_year")(e.currentTarget.checked)} />
          <span>{t("everyYear")}</span>
        </label>
      </div>
      {!checked.ok && checked.why === "dates" && form.starts_on && form.ends_on && (
        <p className="error" role="alert">{t("datesBackwards")}</p>
      )}
      <div className="answer-row">
        <button type="submit" className="button" disabled={working || !checked.ok}>
          {working ? t("working") : t("add")}
        </button>
        {added && <span className="badge clean">{t("added")}</span>}
      </div>
      <ErrorMessage error={error} />
    </form>
  );
}

/** Takes a closure back, in two steps: the row stays, on record, and the figures stop
 * reading it. */
export function WithdrawClosure({ id }: { id: number }) {
  const t = useTranslations("closures");
  const router = useRouter();
  const [confirming, setConfirming] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);

  async function withdraw() {
    setWorking(true);
    setError(null);
    const result = await apiSend("POST", `/closures/${id}/withdraw`, {});
    setWorking(false);
    if (!result.ok) {
      setError(result.error);
      return;
    }
    setConfirming(false);
    router.refresh();
  }

  return (
    <>
      {!confirming ? (
        <button type="button" className="link-button" onClick={() => setConfirming(true)}>
          {t("withdraw")}
        </button>
      ) : (
        <div className="confirm">
          <span>{t("withdrawConfirm")}</span>
          <button type="button" className="button danger" disabled={working} onClick={withdraw}>
            {working ? t("working") : t("withdrawYes")}
          </button>
          <button type="button" className="link-button" onClick={() => setConfirming(false)}>
            {t("cancel")}
          </button>
        </div>
      )}
      <ErrorMessage error={error} />
    </>
  );
}
