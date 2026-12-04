import { setRequestLocale } from "next-intl/server";
import { requireUser } from "../../src/api/server";
import { redirect } from "../../src/i18n/navigation";

// Each person's first screen is the one their week starts with: Suha's, the branches and
// what each figure is missing (M-020); Rania's, the weekly report, "tell me which file to
// open first" (M-017).
export default async function Home({ params }: { params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  setRequestLocale(locale);
  const user = await requireUser();
  redirect({ href: user.role === "resolver" ? "/report" : "/dashboard", locale });
}
