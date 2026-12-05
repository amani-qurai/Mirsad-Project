import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";
import { ROOT, sampleFile } from "./stack";

// One happy path per locale (M-025): Rania uploads a week's file, finds it in the weekly
// report and answers a question; Suha reads the branch figure, opens it, and switches
// language. Screenshots of every screen, in both directions, are the AC-8 evidence.
//
// Labels come from the locale files themselves, so a test never carries its own copy of a
// string (NN-1): rename a label and the test follows.

type Messages = Record<string, Record<string, string>>;
const messages = (locale: string): Messages =>
  JSON.parse(readFileSync(resolve(ROOT, "frontend/messages", `${locale}.json`), "utf-8"));

const WEEK = "2026-11-28"; // the week after the seed's last (setup.ts)
const WEEK_END = "2026-12-04";
const RANGE = `start=2026-11-14&end=${WEEK_END}`; // the two seeded weeks and the uploaded one
// Every branch has a file for the seeded weeks only: over them the branches are whole, so
// they are ranked and drawn. With the uploaded week added, every branch but the one
// uploaded is missing days, and nothing is ranked (D-035): the right answer, not a chart.
const SEEDED = "start=2026-11-14&end=2026-11-27";

const RUNS = [
  { locale: "ar", other: "en", dir: "rtl", lang: "ar-PS", branch: "nablus" },
  { locale: "en", other: "ar", dir: "ltr", lang: "en-PS", branch: "hebron" },
] as const;

async function signIn(page: Page, locale: string, t: Messages, username: string) {
  await page.goto(`/${locale}/sign-in`);
  await page.getByLabel(t.signIn.username).fill(username);
  await page.getByLabel(t.signIn.password).fill(process.env.E2E_PASSWORD!);
  await page.getByRole("button", { name: t.signIn.submit }).click();
}

async function evidence(page: Page, name: string) {
  // The screen as it opens: what a person sees first. A whole page of lines runs to
  // thousands of pixels and shows nothing more about direction.
  await page.screenshot({ path: test.info().outputPath(`${name}.png`) });
}

for (const run of RUNS) {
  test(`the week, from upload to figure, in ${run.locale}`, async ({ page }) => {
    const t = messages(run.locale);
    const file = sampleFile(run.branch, WEEK);

    // Rania signs in and lands on her weekly report, in her language and direction.
    await signIn(page, run.locale, t, "rania");
    await expect(page).toHaveURL(new RegExp(`/${run.locale}/report$`));
    await expect(page.locator("html")).toHaveAttribute("dir", run.dir);
    await expect(page.locator("html")).toHaveAttribute("lang", run.lang);

    // She uploads the week's file; it is kept, read, and its lines counted.
    await page.goto(`/${run.locale}/upload`);
    await page.locator('input[type="file"]').setInputFiles(file);
    await page.getByRole("button", { name: t.upload.submit, exact: true }).click();
    await expect(page.getByText(t.upload.rowsIn, { exact: true })).toBeVisible();
    await expect(page.getByText(t.upload.rowsInTotals, { exact: true })).toBeVisible();
    await evidence(page, `${run.locale}-1-upload`);

    // The weekly report lists it under its week.
    await page.goto(`/${run.locale}/report/${WEEK}`);
    await expect(page.getByText(file.name, { exact: true })).toBeVisible();
    await evidence(page, `${run.locale}-2-report`);

    // She answers one product question; the answer is on record under her name.
    await page.goto(`/${run.locale}/questions`);
    const answers = page.locator("#answers tbody tr");
    const before = await answers.count();
    const yes = t.questions.yesSame.split("«")[0];
    await page.locator("#products button", { hasText: yes }).first().click();
    await expect(answers).toHaveCount(before + 1);
    await expect(answers.first()).toContainText("رانيا");
    await evidence(page, `${run.locale}-3-questions`);

    await page.getByRole("button", { name: t.account.signOut }).click();
    await expect(page).toHaveURL(new RegExp(`/${run.locale}/sign-in`));

    // Suha signs in on the branches screen.
    await signIn(page, run.locale, t, "suha");
    await expect(page).toHaveURL(new RegExp(`/${run.locale}/dashboard`));
    await page.goto(`/${run.locale}/dashboard?${SEEDED}`);
    await expect(page.locator("main svg").first()).toBeVisible();
    await evidence(page, `${run.locale}-4-branches`);

    // The branch's figure opens to its lines: a chart of whole weeks, and the lines.
    await page.goto(`/${run.locale}/dashboard/${run.branch}?${RANGE}`);
    await expect(page.locator("main svg").first()).toBeVisible();
    await expect(page.locator("main table tbody tr").first()).toBeVisible();
    await evidence(page, `${run.locale}-5-branch`);

    // Switching language keeps the same branch and the same days (D-045), and mirrors.
    await page.getByRole("link", { name: t.locale.switch }).click();
    await expect(page).toHaveURL(new RegExp(`/${run.other}/dashboard/${run.branch}\\?${RANGE}$`));
    await expect(page.locator("html")).toHaveAttribute("dir", run.dir === "rtl" ? "ltr" : "rtl");
    await expect(page.locator("main svg").first()).toBeVisible();
    await evidence(page, `${run.locale}-6-switched-to-${run.other}`);
  });
}
