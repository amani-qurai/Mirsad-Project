"use client";

import { useTranslations } from "next-intl";

// A page that could not be drawn: worded from INTERNAL_ERROR, never Next's English page
// (NN-6). Nothing was changed, so trying again is safe.
export default function PageError({ reset }: { error: Error; reset: () => void }) {
  const errors = useTranslations("errors");
  const t = useTranslations("common");
  return (
    <main className="page narrow-wide">
      <p className="error" role="alert">
        {errors("INTERNAL_ERROR")}
      </p>
      <p>
        <button type="button" className="button" onClick={reset}>
          {t("tryAgain")}
        </button>
      </p>
    </main>
  );
}
