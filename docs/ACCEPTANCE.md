# Acceptance walkthrough

The nine acceptance criteria, how to see each one on a clean machine, and the ones **not met** in block one, with when they are expected instead (PROJECT-PLAN §12: "with the unmet ones named"). Task M-027.

**Where the wording comes from.** The original list lives in the brief, which is not in this repository. Each criterion below is the requirement as `ADR-0001` §2 records it against its AC number, with the client's words where the ADR quotes them. If the brief's wording differs, the brief wins and this table is corrected.

**Setup for every step:** a clean machine, `docker compose up --build -d --wait`, the two accounts (`DELIVERY.md` §3), and the sample year (`docker compose exec api python -m app.manage seed`). The sample is synthetic (NN-11), and every fault it carries is one a real branch file has (D-043).

---

## Summary

| AC | The criterion | Task | Block one |
|---|---|---|---|
| 1 | `docker compose up` on a clean machine | M-001, M-002, M-027 | **Met**, after the fix found by this walkthrough |
| 2 | Every rejected row is kept with its reason and stays viewable | M-003, M-017, M-021 | **Met** |
| 3 | Two differently written names are the same product only above a published threshold; below it the system asks | M-013 (reduced), M-014, M-015 | **Partly met**: it asks and never merges below; there is no fuzzy score or threshold yet |
| 4 | An answer given once is applied to every later upload | M-014, M-016 | **Met** |
| 5 | Any figure traces back to the raw rows it came from | M-003, M-018, M-021 | **Met** |
| 6 | An ambiguous date is flagged, never guessed | M-006 | **Met** |
| 7 | Arabic-Indic digits, thousands separators and trailing currency text are read | M-005 | **Met** |
| 8 | Arabic and English, the whole interface mirrored, charts included; switching language redraws the charts correctly in both directions | M-010, M-019, M-025 | **Met**, with screenshots of every screen in both directions from every CI run |
| 9 | A seeded demo: 11 branches, about a year of deliberately messy data, the questions and the report populated on first open | M-024 | **Met** |

**Not met, and when:**

- **AC-3, the threshold.** Block one matches only spellings already known (D-018). Everything else is a question or a new product, so the queue is large and honest rather than tuned. The fuzzy score, its threshold in configuration, and the threshold shown on screen are M-013's remainder, **block two (from 4 January)**, tuned against Rania's real answers.
- **AC-8's evidence is now automated** (M-025, D-046): `make e2e`, and CI on every PR, walk one happy path in each language and keep a screenshot of each screen. What it does not check is whether a screen *looks* right: a person still reads the screenshots.

---

## The walkthrough

Signed in as **rania** unless a step says **suha**.

### AC-1 — one command on a clean machine

1. On a machine that has never run Mirsad: `git clone`, `cd`, `docker compose up --build -d --wait`.
2. Open http://localhost:8000/health and http://localhost:3000.

**Expect:** the health check answers; the sign-in page opens in Arabic. No step needs anything installed beyond Docker.

### AC-2 — nothing is thrown away

1. **Weekly report**, week of 28 November. Hebron's file says what is missing from its total and counts its rejected lines by reason.
2. **Branches**, the same week. Open Hebron's rejected amount.

**Expect:** each rejected line is listed with its file, its line number and its reason in the reader's language, and with its cells exactly as they arrived. The number of lines and their amount match the weekly report.

### AC-3 — ask instead of guessing

1. **Questions.**

**Expect:** spellings the catalogue does not know are asked, each with its rows, branches and the suggestion its product code gives, never merged. Arabic and English names are never matched to each other; each is asked (D-018). **Not yet:** a score or threshold on screen (see above).

### AC-4 — answered once, remembered

1. **Questions.** Note the counts at the top. Accept the suggestion on one product question.
2. Open **Questions** again.

**Expect:** one question fewer, and every line with that spelling settled, in every branch and every week at once, and in every later upload (D-027). The answer is listed under **Answers on record** (الأجوبة المسجّلة) with **رانيا** and the day. Take it back from there: the lines become a question again, and the answer stays on record, marked taken back by **rania**.

### AC-5 — every figure to its lines

1. As **suha**: **Branches**, the week of 28 November. Open Nablus's total.
2. Open the lines missing from it (waiting on a question, rejected).

**Expect:** the lines listed add up to the figure they open from, each with its file, its line number and its cells as they arrived.

### AC-6 — dates flagged, not guessed

1. **Questions**, as **rania**: Ramallah's changed date format (its till moved from month-first to day-first on 17 October).
2. **Weekly report**: Ramallah's files from that date.

**Expect:** the change holds the file and asks which reading is right; nothing from the held lines reaches a total until it is answered. A date that fits two readings and has no evidence either way is held with both candidate dates.

### AC-7 — Arabic-Indic digits and currency text

1. **Branches**, week of 28 November: open Hebron's figure (Arabic-Indic digits in half its dates).
2. **Questions**: a Jenin spelling with a `?` in it, such as «كاسات شاي ? قطع». Jenin's till turned the Arabic-Indic digits in names into `?` before the file reached us (D-011).

**Expect:** a line that arrived as `٢٩/١١/٢٠٢٦` is placed on 29/11/2026, and its cells still show it as it arrived. Jenin's `?` is kept as received and asked about, never matched by guessing the lost digit. Thousands separators and trailing currency text (`1,250.00 ₪`, `185 شيكل`) are read by `domain/numbers`; the sample files do not carry them, so they are shown by its tests (M-005), not on screen.

### AC-8 — two languages, mirrored, charts included

1. **Branches**, in Arabic. Note the bar chart: branches read from the right, the value axis on the right.
2. Switch to English with the switch at the top.
3. Open a branch: the weekly line chart.

**Expect:** the whole page mirrors, including the charts, without reloading by hand. Numbers, money and dates follow the language, in Western digits (D-024). Nothing on the page is left in the other language.

### AC-9 — a seeded demo

1. On the clean machine, before any upload: `docker compose exec api python -m app.manage seed`.
2. Sign in.

**Expect:** under a minute. Eleven branches over 52 weeks, ending with the week of 28 November; the questions and the weekly report are full on first open; the week of 28 November ranks nine branches, with Qalqilya held (pre-VAT amounts) and Tulkarem unverified (hand-recorded).

---

## Result of the run

Run on 5 December 2026 on a fresh clone (`DELIVERY.md` §7). Every step above behaved as written, after three fixes the run itself found: the web image would not build (AC-1), the language switch dropped the chosen range (AC-8), and one Arabic sentence did not agree with its number (D-045).
