import { defineRouting } from "next-intl/routing";
import { DEFAULT_LOCALE, INTL_TAG } from "../locale";

// next-intl's locale is the Intl tag (so ICU arguments get Western digits, D-024);
// the URL shows the short form, /ar and /en.
export const routing = defineRouting({
  locales: [INTL_TAG.ar, INTL_TAG.en],
  defaultLocale: INTL_TAG[DEFAULT_LOCALE],
  localePrefix: {
    mode: "always",
    prefixes: { [INTL_TAG.ar]: "/ar", [INTL_TAG.en]: "/en" },
  },
  // The system opens in Arabic for everyone; English is one click away. Browser
  // language is not used: Rania's laptop may well be set to English.
  localeDetection: false,
});
