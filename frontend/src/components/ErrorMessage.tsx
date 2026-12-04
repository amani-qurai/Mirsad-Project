"use client";

import { useTranslations } from "next-intl";
import type { ApiError } from "../api/types";

// An API error, worded in the reader's language from its code (NN-6). A code the
// interface has no words for is shown as INTERNAL_ERROR, never as the raw code.
export function ErrorMessage({ error }: { error: ApiError | null }) {
  const t = useTranslations("errors");
  if (error === null) return null;
  const code = t.has(error.code) ? error.code : "INTERNAL_ERROR";
  return (
    <p className="error" role="alert">
      {t(code, error.context)}
    </p>
  );
}
