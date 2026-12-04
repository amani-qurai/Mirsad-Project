import { hasLocale } from "next-intl";
import { getRequestConfig } from "next-intl/server";
import { MARKET, localeOf } from "../locale";
import { routing } from "./routing";

export default getRequestConfig(async ({ requestLocale }) => {
  const requested = await requestLocale;
  const locale = hasLocale(routing.locales, requested) ? requested : routing.defaultLocale;
  return {
    locale,
    timeZone: MARKET.timeZone,
    messages: (await import(`../../messages/${localeOf(locale)}.json`)).default,
  };
});
