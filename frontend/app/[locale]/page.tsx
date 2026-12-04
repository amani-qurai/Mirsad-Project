import { setRequestLocale } from "next-intl/server";
import { requireUser } from "../../src/api/server";
import { redirect } from "../../src/i18n/navigation";

// The first screen is the weekly report: "tell me which file to open first".
export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  await requireUser();
  redirect({ href: "/report", locale });
}
