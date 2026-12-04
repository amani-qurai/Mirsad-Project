import { Fragment } from "react";
import { formatListParts } from "../format";
import type { Locale } from "../locale";

// Names joined the way the language joins them, each isolated so its own direction
// cannot carry the commas and «and» away with it.
export function NameList({ locale, names }: { locale: Locale; names: string[] }) {
  return (
    <>
      {formatListParts(locale, names).map((part, i) =>
        part.type === "element" ? <bdi key={i}>{part.value}</bdi> : <Fragment key={i}>{part.value}</Fragment>,
      )}
    </>
  );
}
