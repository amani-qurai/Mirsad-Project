"use client";

import { useLocale, useTranslations } from "next-intl";
import type { ApiError } from "../api/types";
import { wordContext } from "../context";
import { localeOf } from "../locale";

// An API error, worded in the reader's language from its code (NN-6). A code the
// interface has no words for is shown as INTERNAL_ERROR, never as the raw code.
export function ErrorMessage({ error, names }: { error: ApiError | null; names?: Map<string, string> }) {
  const t = useTranslations("errors");
  const locale = localeOf(useLocale());
  if (error === null) return null;
  const code = t.has(error.code) ? error.code : "INTERNAL_ERROR";
  return (
    <p className="error" role="alert">
      {t(code, wordContext(error.context, locale, names ?? new Map()))}
    </p>
  );
}
