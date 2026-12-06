# Mirsad — Decisions

The client thread closed on 9 November 2026. From then on, when a question comes up that the client has not answered, **the developer decides it, writes it here with the reason, and keeps building.** A written assumption that turns out wrong costs an hour to change; a week of waiting costs a week.

Each entry says what was decided, why, and what would make us revisit it. Newest last. An entry is never deleted: if one is reversed, a later entry says so and points back.

| | |
|---|---|
| **Owner** | Amani |
| **Reviewer** | Imam |
| **Source of the rule** | Imam's closing letter, 9 Nov 2026 |

---

## D-001 — The SPEC.md gate is waived

**Decided:** 9 Nov 2026 · **By:** Imam, recorded by Amani

CLAUDE.md said no application code until `docs/SPEC.md` was approved. Imam's closing letter instructs building to start now, from the plan's task IDs, without a specification document. `SPEC.md` was never written.

Scope is now defined by three things together: the task list in `PROJECT-PLAN.md` §7, the client's own words in `discovery/`, and this file. Where they disagree, the newer entry here wins, then the client's words, then the plan.

**Revisit if:** a reviewer finds a task being built against two incompatible readings of the scope. Then write the missing part of the spec, not the whole document.

## D-002 — Delivery dates, final

**Decided:** 9 Nov 2026 · **By:** Imam

| | Date |
|---|---|
| Block one → Rania | **Sat 12 Dec** |
| Block one → Suha | **Tue 22 Dec** |
| Freeze, then review | review **Sun 27 Dec** |
| Block two | from **Mon 4 Jan** |
| Phone view (M-029) | block two, January |

These replace the 5 / 15 / 20 December dates in `PROJECT-PLAN.md` §1.11 and §7. The week lost waiting on the client thread is absorbed here and is not counted against build time.

## D-003 — Tulkarem is read, marked and excluded — not left unread

**Decided:** 9 Nov 2026 · **By:** Imam

**Reverses** `PROJECT-PLAN.md` §1.10 and the client's reply 003 §4, which said not to ingest the hand-typed Word files in block one.

The closing letter says: ingest, mark, exclude from rankings, keep readable. Its first build step includes a `.docx` reader. Tulkarem's rows therefore enter the system as `unverified_source` (M-034): readable in drill-down, counted in the data quality report, and **never** in a ranking or comparison.

**Why this is the safer side of the reversal:** a file that is read and marked can be shown to the owner with its gaps named. A file that is never read is a silent hole in the chain's total.

**New dependency:** `python-docx`, which ADR-0001 did not list. It only reads tables and paragraphs; nothing else in the stack changes.

## D-004 — M-035 (the retrospective) runs after block one

**Decided:** 9 Nov 2026 · **By:** Imam

`PROJECT-PLAN.md` §1.15 scheduled it before Sprint 1. The closing letter moves it to after block one is delivered. The review notes have arrived and are stored with the other client files (D-006).

## D-005 — The client thread is closed; update 004 is superseded

**Decided:** 9 Nov 2026 · **By:** Imam

The closing letter is the last client document. It states there would be no update 004; `discovery/CLIENT-UPDATE-004.md` exists and was recorded as sent on 11 Nov. Both are kept as written. **Where they disagree, the closing letter wins** — in particular on the Tulkarem decision (D-003) and on when M-035 runs (D-004).

No further questions go to Suha or Rania. Open questions are decided here.

## D-006 — Real client files live in `/data/`, never in git

**Decided:** 9 Nov 2026 · **By:** Amani

The six weeks of exports and the review-notes workbook are unpacked into `/data/` at the repository root, which `.gitignore` excludes. `.gitignore` also gained `*.docx`, because the Tulkarem files would otherwise have been committable (non-negotiable 11).

Tests never use these files. Test fixtures are synthetic and generated in the test itself.

## D-007 — The Rania meeting is recorded as requirements, not as a transcript

**Decided:** 9 Nov 2026 · **By:** Amani

The meeting notes describe manual corrections Rania has made for years that her employer does not know about. This repository is public. `discovery/RANIA-MEETING.md` records **what the system must do** because of those facts — and the file-by-file inventory — but not her words about her employer or her own habits.

## D-008 — The two Jenin week-03 files are byte-identical

**Decided:** 9 Nov 2026 · **By:** Amani

`week-03/jenin-2026-10-11.csv` and `jenin-2026-10-11-FINAL.csv` have the same SHA-256. The closing letter describes the second as a fuller re-export of the same day, which would differ.

**Decision:** treat the pair as what it is — an exact duplicate upload (`FILE_EXACT_DUPLICATE`). The restatement path (`FILE_PERIOD_RESTATED`) still gets built and tested, against synthetic fixtures, because it is in M-010's scope regardless.

**Revisit if:** a corrected Jenin file turns up. Asked of Imam; not blocking.

## D-009 — Readers return text, not typed values

**Decided:** 9 Nov 2026 · **By:** Amani · **Task:** M-008

Every reader returns the same shape: a header, and rows of cells **as the file presented them**, as strings. No date parsing, no number parsing, no encoding repair at this stage.

**Why:** the hard decisions — is `10/03/2026` the 3rd of October or the 10th of March, is `٣٤٦٫٠١` a number — belong to `domain/dates` and `domain/numbers`, where they can be held when ambiguous. A reader that let pandas infer types would make those decisions silently, before anything could flag them. It is also what keeps the raw row intact for drill-down (non-negotiable 7).

Excel cells that are stored as numbers are written out with Python's shortest round-trip form (`346.01`, not `346.0100000001`). Excel cells stored as real dates are written as ISO `YYYY-MM-DD` and the conversion is recorded on the row. None of the 67 current files contain any.

## D-010 — Encodings: UTF-8, then Windows-1256, otherwise refuse

**Decided:** 9 Nov 2026 · **By:** Amani · **Task:** M-008

A text file is decoded as UTF-8 (a BOM is noted and stripped). If that fails, it is decoded as Windows-1256 — but only accepted if its non-ASCII characters are Arabic. Anything else is `FILE_ENCODING_UNDETECTED`, rejected, never guessed.

Windows-1256 decodes almost any byte sequence without error, so "it decoded" is not evidence it decoded correctly. The Arabic check is what stops a Latin-1 file becoming plausible-looking nonsense.

## D-011 — Jenin's till lost characters before the file reached us

**Decided:** 9 Nov 2026 · **By:** Amani

Jenin's export is Windows-1256, which has no Arabic-Indic digits. Product names that contained them arrive with literal `?` in their place (`مقلاه ?? سم`). The information is gone at source; no decoder recovers it.

**Decision:** the reader keeps the `?` exactly as received. Product matching (M-013) must treat `?` as an unknown character, not a literal — so `مقلاه ?? سم` can be *held* against `مقلاة 28 سم`, never auto-merged. Recorded here so it is not "fixed" quietly in the reader.

## D-012 — Header mapping: known names only, every column accounted for

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-008

Each branch's column names map to eight standard fields: transaction id, date, product code, product name, quantity, amount, discount, notes. The table of known names in `backend/app/pipeline/headers.py` holds **exactly the headers seen in the six weeks of real files**, nothing guessed beyond them.

- Headers are compared after case, spacing and underscores are ignored. No Arabic letter normalisation is applied — exact names have been enough, and any Arabic rule belongs in `domain/arabic` (NN-5).
- **A column nobody recognises holds the file** (`FILE_HEADERS_UNRECOGNISED`) rather than being dropped. A new column can change what the others mean — Jenin's separate discount column is exactly that case. A person names the column once and the answer is remembered for that branch.
- **Date and amount are required.** Product, code, quantity and transaction id are not: Tulkarem's Word table has no id and no code, and still has to be read (D-003). What a missing field means for each row is validation's decision (M-009), not the mapper's.
- **`AMOUNT_EXVAT` marks the file's amounts as pre-VAT.** The mapping records it so the data quality report can say so. Nothing multiplies by 1.16 at this stage, or silently at any stage.

**Result on the real files:** all 67 branch files map completely. The six Qalqilya files are marked pre-VAT. The review-notes workbook is held, correctly, because it is not a branch export.

**Revisit if:** a till changes its export headers. That arrives as a held file with the unknown column named, which is the intended behaviour.

## D-013 — A repeated transaction id is a duplicate only when the whole row repeats

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-009

The error catalogue said *same transaction id twice in one file → rejected*. The real files say otherwise: **Ramallah has 102 ids that appear more than once inside the same weekly file, and in every case the rows are different sales** — different product, date and amount. The till restarted its numbering. Applying the catalogue rule would have deleted 110 real Ramallah sales, at the branch whose figures matter most at the review.

- **Same id, every cell identical** → `TXN_DUPLICATE_WITHIN_FILE`, rejected, pointing at the line it copies. None exist in the six weeks; the rule stays because a re-sent line is a real possibility.
- **Same id, different content** → `TXN_ID_REUSED`, a **warning** on every row involved. All are kept and counted. The row is identified by its content, not its id.

This updates the design intent in `.claude/skills/mirsad-conventions/references/error-codes.md`. Repeats *across* weeks for the same branch (Salfit and Ramallah both restarted at 1) are M-010's job.

## D-014 — The first rejection report checks presence only

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-009

The report runs before any cleaning, so it judges only whether a value is **there**, not whether it is **valid**. Whitespace counts as empty.

| Missing | Outcome | Why |
|---|---|---|
| Date | rejected | Cannot be placed in a week |
| Amount | rejected | Nothing to count |
| Product name | warning, scope `{total}` | Counted in the branch total, left out of product figures. A code without a name is still missing: codes never identify a product alone (M-012) |
| Quantity | warning | Amount still counts; left out of quantity figures |
| Transaction id (column present, cell empty) | warning | Kept, identified by content |

A file with **no** id column at all — Tulkarem — gets one file-level fact (`fields_absent`), not a warning on every row.

Parsing dates and amounts adds its own findings later (M-005, M-006). Amounts are therefore **not totalled** in this report yet: summing text would mean parsing it here, outside `domain/numbers`.

**In a batch, the first of two byte-identical files is kept** and the second is `FILE_EXACT_DUPLICATE`. Files are taken in name order, so of the Jenin week-03 pair, `…-FINAL.csv` is the one kept. The rows are identical, so the totals do not depend on which.

**Result on six weeks:** 23,233 rows in · 23,080 kept · 153 rejected (86 no date, 67 no amount) · 774 outside product figures · 212 Ramallah rows with reused ids, all kept · 0 held (nothing in this stage can be held; dates and matching will add them).

## D-015 — How day/month order is decided, and the file name's part in it

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-006

A value like `10/03/2026` is decided once per file, from evidence, in this order:

1. **The value itself.** `30/09/2026` has one valid reading; `10/10/2026` reads the same both ways.
2. **The rest of the file.** If every value that *can* only be read one way agrees, the ambiguous ones follow it. `DATE_FORMAT_INFERRED`, warning, evidence `file`.
3. **The week the file covers**, taken from its name (`<branch>-<YYYY-MM-DD>…`, the date being the week's first day). Only one reading of `10/04/2026` falls in 4–10 October. Evidence `week`.
4. **Otherwise held**: `DATE_FORMAT_AMBIGUOUS`, with both candidate dates.

If the file and the week point different ways for a value, that value is **held**, not chosen.

**Why the week is needed:** 4–10 October has no day above 12, so the week-02 files of every branch carry no evidence of their own. Without step 3, about 2,000 rows a year in weeks like that would sit in the held queue for a decision the week already answers.

**Why the name is acceptable evidence:** it is used *only* to choose between two readings the value already allows. It never moves a date, and a date outside the week is held (`ROW_DATE_OUT_OF_RANGE`), not corrected. A file whose name does not follow the pattern is still read; its ambiguous dates are held.

**Two-digit years** (Salfit, `28/09/26`) are read as 20yy. A year-first reading of a two-digit value is not considered: no till writes one, and the week check would catch it.

**Result on six weeks:** every date in every file falls inside its own week. Nothing unparseable, nothing out of range, nothing ambiguous left over.

## D-016 — A change in a branch's date format holds the file

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-006

Imam's letter asks for *"a loud failure when a branch's format changes."* When a branch's file is read in a different day/month order from its previous file — or a single file contains both orders — the file gets `FILE_DATE_FORMAT_CHANGED`, **held**. Every usable row in it waits for one confirmation; the rows are not rejected and nothing is re-read.

Held rather than a warning because the risk is exactly the one this project exists for: in the week a till switches, an ambiguous date read the old way is a plausible wrong number. One click from Rania is cheap; a silently mis-dated week is not.

**Result on six weeks:** Ramallah reads month-first in weeks 1–3 and day-first from week 4, matching the closing letter. Week 4 (18 Oct, 495 rows) is held. No other branch changes.

**Known noise, kept on purpose:** 8,236 rows carry `DATE_FORMAT_INFERRED`, so "rows with warnings" is dominated by it and the 774 missing-product rows are harder to see. The per-row code stays because drill-down must show how each date was read. **Revisit in M-017**: the data quality screen should state the inference once per file and list the rows behind it, rather than count it beside warnings that need attention.

## D-017 — Three normalisation rules added from the real names

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-004

The rule table in `.claude/skills/mirsad-conventions/references/arabic-normalisation.md` was written before the files arrived. Applied to the 116 real product spellings, it had two defects and one gap:

- **A decimal point was deleted as punctuation**, so `1.5` became `15` — a 1.5 L jug and a 15 L box would share a key. A decimal mark between digits (`.`, `,`, `٫`) is now kept, as `.`.
- **`×` was deleted but `x` kept**, so `120×170` never matched `120x170` — the same rug, written both ways. `×` between digits now becomes `x`.
- **`6pc` vs `6 PC`, `1.7L` vs `1.7 L`**: a space is now inserted wherever digits meet letters.

The rule table is updated with all three and their reasons. No existing rule was weakened.

**Result:** 116 spellings → 96 comparison keys. Of the 20 merges, every one is the same product; **no key appears under two product codes.** The remaining 96 keys cover 25 products, mostly because Arabic and English names are never matched to each other — by design, that is a person's decision, made once.

## D-018 — Block-one matching: known spellings match, everything else is new or a question

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-013 (reduced, per `PROJECT-PLAN.md` §7.1)

No fuzzy scoring in block one. A spelling matches only if it is already known — exactly, or by its `domain/arabic` key. Otherwise:

- **It has a candidate** (its product code belongs to a known product, or the same spelling is already waiting) → **held**, `PRODUCT_MATCH_UNCONFIRMED`, with the candidate as a one-click suggestion.
- **It has no candidate at all** → **a new product**, `PRODUCT_NEW`. Visible and fixable; a wrong merge would not be.
- **Its name and code point at different products** → **held**, `PRODUCT_NAME_CONFLICT`.

**The code suggests; it never decides.** A name the catalogue does not know is never filed under a product because of its code (product code eras, M-012). **Lost characters** (Jenin's `?`, D-011) match only a spelling a person has confirmed, never by key, and never create a product.

**One answer per spelling.** The resolve queue lists spellings, not rows; confirming one resolves every row with it, in every later file. A person's answer about a name/code pairing also accepts that pairing.

**A product question does not remove a sale from its branch's total.** This changes how "held" works, and it is the important part of this entry. CLAUDE.md says held rows are "excluded, and counted out loud." Applied to the whole row, an unconfirmed spelling would remove about two thirds of week one's sales from the branch totals — the plausible wrong number Rania is most afraid of. So each held finding withholds the row only from the figures it affects:

| Held because of | Withheld from |
|---|---|
| The date (ambiguous, out of the week) | everything |
| The product (unconfirmed, conflict) | product and quantity figures; **still in the branch total** |

The row is still counted out loud as held. Its completeness statement reads, for example, *"this branch's total includes 412 rows whose product is not yet confirmed."* The quantity scope now also requires the product scope, as the error-code reference always said.

**Result on six weeks:** 25 products, one per code, none invented. **78 spellings** wait for a person, every one with a single suggestion, and every suggestion is correct on inspection. No conflicts. 22,585 rows count in branch totals; 7,816 in product figures before any answers. **Answering the 78 questions** — simulated by accepting each suggestion — **brings product figures to 21,829 rows and leaves 0 questions**, with still 25 products.

**Revisit in block two:** Rania's 78 answers are the labelled data the fuzzy thresholds will be tuned against.

**Display names** are the first spelling seen (`ELEC KETTLE 1.7L`, `Glass Jug 1,5 L`). They are defaults a person can rename; nothing depends on them.

## D-019 — Amounts: Decimal, read with certainty or held

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-005

Every amount in the six weeks is plain (`457.93`, `-570.65`, `647`). The parser still reads what a till or a typed sheet can produce — Arabic-Indic digits, `٫` and `٬`, `1,234.50` and `1.234,50`, a currency word or `₪` at either end, a minus sign, a trailing minus, accounting brackets — because a format change arrives without notice.

- **A lone comma before exactly three digits (`1,500`) is ambiguous**: one and a half, or fifteen hundred. `ROW_AMOUNT_AMBIGUOUS`, **held** from totals with both candidates. Never guessed.
- **Anything else unreadable** → `ROW_AMOUNT_UNPARSEABLE`, rejected, with the value.
- **An unreadable quantity** is a warning; the amount still counts, the row leaves quantity figures.
- **Money is `Decimal`**, and is written to JSON as text, never as a float.

**Every count in the report now has its worth beside it**: in totals, held from totals, rejected, and in totals but outside product figures. *"This branch's total includes 34 rows with no product, worth ILS 2,100"* can now be written from the report.

**Result on six weeks:** nothing unreadable or ambiguous. The branch totals, the money held from them (Ramallah week 4) and the money in rejected rows all add up to the agora. *(Amounts removed in M-026: the client's figures do not belong in a public repository, D-044.)*

## D-020 — Returns: flipped where the till says RTN, recorded every time

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-011

- **Negative amount** → a refund, as written. Eight branches.
- **Positive amount with `RTN` in the notes** → a refund: the sign is flipped **and the row carries `ROW_RETURN_SIGN_FLIPPED`**, so the correction Rania has made by hand for four years is now visible and traceable. Jericho and Salfit.
- **Negative and `RTN`** → already a refund; not flipped twice.
- Only `RTN` is recognised. Another word (`refund`, `مرتجع`) is not assumed to mean the same until it is seen in a file and confirmed here.
- **A file with 50 or more sales and no refunds at all** → `FILE_NO_RETURNS`, a warning: the figures stand, with the caveat that refunds may be recorded elsewhere or not at all.

**Result on six weeks:** 98 `RTN` rows flipped (Jericho 52, Salfit 46). Branch totals fell by exactly twice the refunds: read naively, they had been added as sales instead of subtracted. **All six Tulkarem files have no refunds** and are flagged; no other file is.

## D-021 — Qalqilya's VAT waits for one decision; Jenin's discount is deducted and stated

**Decided:** 10 Nov 2026 · **By:** Amani · **Task:** M-017 (VAT and discount findings)

**The evidence, from the real files.** Median unit price per product, against Nablus:

| | Ratio | Reading |
|---|---|---|
| Qalqilya | **0.863** | = 1 ÷ 1.16. Pre-VAT, as the header `AMOUNT_EXVAT` says |
| Jenin, rows with a discount, amount column | 0.998 | The amount is the **list price, before discount** |
| Jenin, same rows, amount − discount | 0.896 | ~10% off, on 17% of rows |
| Every other branch | 0.997–1.007 | Net of discount, VAT included |

**Qalqilya — VAT.** Imam's letter: *"Do not silently apply the 1.16 … let it be a decision that is visible."* A file whose amounts are pre-VAT gets `FILE_AMOUNTS_EX_VAT`, **held**, with the suggested rate (16%, in `app/config.py`). Its money is shown as *held from totals*, not hidden and not multiplied. A person decides **once per branch**; from then on every file of that branch has VAT added and carries `FILE_VAT_ADDED` saying so. VAT is added to refunds too.

**Jenin — discount.** Jenin's file has a discount column and an amount before discount; every other branch's amount already has the discount taken off. The deduction is not a correction of wrong data but reading the file's own columns correctly, so it is **applied, and stated on every file** (`FILE_DISCOUNT_DEDUCTED`, with the row count and the total). A refund of a discounted item gives back what was paid, so the discount reduces the refund's size too. An unreadable discount holds that row from totals.

**Why VAT is held but discount is applied:** the discount is a figure the file itself provides. The VAT correction is a figure *we* would supply, about a branch the owner believes is consistent — and has been, only because of a correction made by hand. That is precisely the decision she should see being made.

**Result on six weeks:**
- **No VAT decision:** all six Qalqilya files held, their money visible as held from totals.
- **After `add_vat("qalqilya")`:** Qalqilya counted with VAT added; one file held (Ramallah week 4).
- **Jenin:** discount deducted on 404 rows (392 sales, 12 refunds), stated per file.

## D-022 — The block-one PR chain merges without a recorded review

**Decided:** 11 Nov 2026 · **By:** Amani

PRs #2–#11 (planning docs, M-008, M-009, M-005, M-006, M-004, M-013, M-011, M-017) are merged into `main` in order without an approving review on GitHub. CLAUDE.md non-negotiable 10 says never merge without review, and the reviewer named above is Imam. Amani judged the team agreed on this chain and chose not to wait for a formal review.

**What this leaves unchecked:** D-018 to D-021 were decided by Amani alone and now reach `main` without a second reader — in particular D-021, which holds Qalqilya's money from totals until a VAT decision is made.

**Revisit if:** Imam reviews the merged chain and disagrees with any of D-018 to D-021 — fix forward on a new task branch. This entry is not a precedent: later PRs go back to review before merge.

## D-023 — The M-001 scaffold ships no user-visible text

**Decided:** 11 Nov 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-001

**The web app renders an empty shell.** `app/page.tsx` is an empty `<main>`, with no page title. Any text it showed would have to go through `t()` with keys in both locales (NN-1), and next-intl only arrives in M-002. Writing a placeholder sentence now would be the first literal string in the repo. `lang` and `dir` are already set once, on `<html>`, from `src/locale.ts` (NN-3); M-002 replaces the fixed default locale with the per-request one.

**Known gap until M-002:** Next.js's built-in 404 page is in English. It replaces itself when M-002 adds a translated `not-found`.

**Health probes return a token, not prose.** `GET /health` on both the API and the web app returns `{"status": "ok"}`. Compose waits on them, and CI calls them after `docker compose up`.

**The layering rule is now a test.** `backend/tests/test_layering.py` fails if anything in `app/domain` imports `app.api`, `app.repositories` or `app.pipeline`. ADR-0001 §8 named import-linter; a 30-line test does the same job without a new dependency. Swap it for import-linter if the rule set grows.

**Compose carries a local-development database password** (`mirsad-local`), overridable by `POSTGRES_PASSWORD`. It is not a secret: every port is bound to `127.0.0.1`, so the database is not reachable from outside the machine. Hosting (ADR-0002) needs a real secret, set on the server and never committed (NN-11). Host ports are overridable too (`DB_PORT`, `API_PORT`, `WEB_PORT`), because a port already in use on the developer's machine should not need an edit to the compose file.

**Revisit if:** the app is deployed anywhere other than a developer's machine. The compose file is for local use and CI; deployment gets its own configuration.

---

## D-024 — Arabic in the interface uses Western digits, everywhere; the URL stays /ar

**Decided:** 3 Dec 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-002

**The finding.** `ar-PS` renders Arabic-Indic digits: `Intl.NumberFormat("ar-PS")` gives «١٬٢٣٤٫٥», and an Arabic plural like «{count, plural, … other {# جدول}}» renders «١٢ جدول». The client's files and reports use Western digits (the conventions skill, i18n-rtl.md), and a figure is the first thing she reads. Our own helpers could pass `numberingSystem: "latn"`, but numbers inside translated sentences are formatted by next-intl with its locale, not by our helpers, so the helpers alone would leave every ICU message with Arabic-Indic digits.

**Decided:**

- **Each locale formats with a tag that pins Western digits:** `ar-PS-u-nu-latn` and `en-PS-u-nu-latn` (`src/locale.ts`, `INTL_TAG`). That tag is next-intl's locale, so the digits are the same in our helpers and inside every sentence. `-u-nu-latn` is part of the BCP 47 standard, not a workaround.
- **The URL stays `/ar` and `/en`** through next-intl's custom prefixes. `<html lang>` is `ar-PS` / `en-PS`, without the digit setting.
- **Market settings live in one place**, `MARKET` in `src/locale.ts`: currency ILS, timezone Asia/Hebron. The shared helpers in `src/format.ts` (`formatCurrency`, `formatNumber`, `formatPercent`, `formatDate`) are the only place numbers, money and dates become text (NN-4). They accept decimal strings, so an amount from the API is formatted exactly, never through floating point.
- **The system opens in Arabic for everyone** (`/` → `/ar`), with browser-language detection off. Rania's laptop may be set to English; English is one click away.
- **The parity gate now also compares placeholders.** `scripts/check_locale_parity.py` fails when a key's Arabic and English sentences use different arguments: an Arabic sentence that dropped `{total}` has the key all the same, and renders without its number.
- **Arabic plurals must cover one, two, few, many and other.** `src/messages.test.ts` checks every plural in `ar.json` (zero falls back to other), and renders every message in both locales, failing on any Arabic-Indic digit.
- **Physical CSS is a failing test**, not a review habit: `src/styles.test.ts` scans `app/` and `src/` for `margin-left`, `text-align: right`, `ml-*` and the rest (NN-2).
- **The language switch keeps its visible word as its name.** It reads «English» on the Arabic page and «العربية» on the English one, with `lang` set so a screen reader pronounces it correctly, and no `aria-label` or `title` replacing the word (WCAG 2.5.3: someone who says "click English" to voice control finds it).

**Closes the gap D-023 left:** the 404 page is translated, in both languages, with a real 404 status.

**Dependencies:** `next-intl` 4.15.1 and `intl-messageformat` 12.2.1 (tests only), pinned exactly. 4.15.1 was chosen over the newest release (4.16.3, published the same day as this task) because it had three weeks of use.

**Revisit if:** the client says she reads Arabic-Indic digits in her reports after all (one edit: drop `-u-nu-latn` from `INTL_TAG`), or a region other than Palestine is added (a new entry in `INTL_TAG`, `HTML_LANG` and `MARKET`).

## D-025 — The database keeps lineage, scope and NN-7 itself

**Decided:** 3 Dec 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-003

**Why in the database, not the code.** F8 outranks every other force (ADR-0001): every figure must trace back to the rows it came from, and nothing that arrived is ever deleted (NN-7). A rule kept by the application holds only while every future feature, script and fix remembers it. A rule the database enforces holds anyway. So migration 1 makes the honesty requirements properties of the schema.

**The chain.** `branches ← uploads ← raw_rows ← row_results → products`, and `findings` on a row or on a whole file.

- **`uploads` keep the file's bytes** (`content`), its sha256 and what it turned out to be (format, encoding, delimiter, sheet). A file can always be read again; a byte-identical second copy is kept and points at the first (`duplicate_of_upload_id`, D-008).
- **`raw_rows` keep the cells exactly as read**, as a JSON array of text or null, with the line a person would look at.
- **`row_results`: one per raw row.** Date, signed amount, quantity, product, severity, scope. Composite foreign keys bind its upload to its raw row's, and its branch to its upload's: a row cannot end up attributed to a branch other than its file's.
- **`findings`: one per reason code**, with its context as a JSON object, on a row or (row null) on the file.

**Enforced by the database:**

- **Every foreign key is `ON DELETE RESTRICT`**, and triggers refuse `DELETE` and `TRUNCATE` on uploads, raw rows, row results and findings. Triggers also refuse any change to a raw row, and to an upload's bytes, fingerprint, name or branch. A row result *can* change: that is how a person's resolution lands.
- **Scope as `CHECK` constraints**, mirroring `pipeline/validate._scope`: in totals → a date and an amount; in product figures → also in totals, with a product; in quantity figures → also in product figures, with a quantity. A rejected row counts nowhere. A held row may still count in the scope its code does not withhold (a held product match stays in the branch total), so the constraint is on *rejected*, not on *held*.
- **A refund is never positive** (D-020).
- **Branch settings that change how a file is read:** `opened_at` / `closed_at`; `return_convention` (`negative` or `rtn_note`, the two D-020 recognises; null until seen); `vat_basis` (`included`, `excluded_held`, `excluded_add_vat`) with `vat_rate` present **exactly** when a person decided to add VAT (D-021), as a fraction (0.16, not 16).

**Migration 1 has no downgrade.** Undoing it would drop every upload and raw row. A development database is reset by recreating it.

**The migration is written by hand and is the source of truth.** The models describe the same tables for queries; `tests/db/test_schema.py` compares them and fails on any difference. The 47 schema tests each try a breach (a delete, an edited raw row, a row under the wrong branch, a total without an amount, VAT as 16) and expect the database to refuse it. They run against real PostgreSQL 16: the triggers are the point, so a stand-in would test nothing. Locally they are skipped without a database; CI sets `MIRSAD_REQUIRE_DB=1`, so a missing database fails the build.

**`docker compose up` migrates before the API starts** (AC-1). Checked from an empty volume.

**Not in this task:** trading schedules (M-030), closures (M-031), holidays (M-032), the unverified-source marker (M-034), product spellings and resolutions (M-014, M-016), users (M-007). Each adds its own migration.

**Developer messages, not user text.** The triggers' exception messages are for logs. The API will answer a refused write with an error code (NN-6).

**Revisit if:** a real need to delete arises (a file uploaded to the wrong tenant, a legal request). That gets its own audited path with a recorded reason, never a relaxed trigger.

---

## D-026 — An upload is kept the moment it arrives, read in the background, one at a time

**Decided:** 4 Dec 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-008 (upload and storage; the reading itself was PR #3)

**The flow.** `POST /uploads` stores the file's bytes at once and answers 202; a background task reads it (ADR-0001 §4.8); `GET /uploads/{id}` shows its status and what it said. Status goes `received → processing → read`, or `failed` when the *job* broke. A file we cannot read is `read`, with its file-level finding: the file was understood well enough to say why it can't be used.

**One upload is one transaction.** Raw rows, row results, findings and what the catalogue learned are written together or not at all. If the job breaks, nothing is half-written, the upload is marked `failed`, and the same stored file is read again later (also on the next API start). Tested by breaking the job half way.

**One upload at a time** (a PostgreSQL advisory lock). The product catalogue is shared by every branch; two files read at once could each create the same new product.

**Two copies sent together are counted once, whichever is read first** (found by Imam's review, on the real Jenin week-03 pair). The lock gives one upload at a time, not first come first served, so "a copy is the later one to be read" let both copies be the original. Now the **lowest id is the original**, read or not yet; every other upload of the same branch's same bytes is its copy. The schema holds it too, as it holds NN-7: a copy must point at an earlier upload of the same branch and the same bytes (a composite foreign key and a check), and a partial unique index allows one counted original per branch and file. Tested by reading the copy first.

**What carries between uploads comes from the database, never from memory:** the same bytes for the same branch → `FILE_EXACT_DUPLICATE`, kept and counted once (D-008); the branch's last date order → `FILE_DATE_FORMAT_CHANGED` (D-016); the product catalogue (D-018); the branch's VAT decision (D-021).

**The catalogue is kept in tables** (`product_spellings`, `product_keys`, `product_codes`, `code_owners`, `pending_matches`), loaded before a file is read and written back after. Product ids are the catalogue's own (1…n); the load refuses a gap, because the catalogue numbers new products `len + 1`.

**A held file holds its rows in the database too.** `FILE_AMOUNTS_EX_VAT` or `FILE_DATE_FORMAT_CHANGED` sets every kept row to `held` and in no figure, as the report already counted it. After a person decides, the file is read again (M-016, replay).

**The branch is never guessed.** It is the branch chosen in the request, or the one the file name says (`nablus-2026-11-14.csv`). Neither → `UPLOAD_BRANCH_UNKNOWN`; both, disagreeing → `UPLOAD_BRANCH_MISMATCH`. In both cases nothing is stored: the request is refused before the file is accepted, and the message says what to do.

**`uploads.detected_format` may be empty.** M-003 required it, which would have made a file in a format we don't read impossible to keep (NN-7). Empty now means "not read yet" or "not a format we read", with the finding saying which.

**The eleven branches are data, in migration 3**, with the settings already decided: `rtn_note` for Jericho and Salfit, `negative` for the other eight (D-020), Tulkarem unknown (no refunds at all); Qalqilya `excluded_held` (D-021). The Arabic names are the places' usual names; the client never wrote them for us, and Rania can rename them (the code is the key). Opening dates are left empty: Salfit "opened in March", but a day that only looks exact is the kind of figure this project refuses to invent.

**No migration can be undone.** Each would drop what a person relies on: uploads and raw rows (NN-7), the catalogue's answers (AC-4), the branches uploads are stored under. A test checks every migration refuses.

**Four new codes, both locales:** `UPLOAD_BRANCH_UNKNOWN`, `UPLOAD_BRANCH_MISMATCH`, `UPLOAD_TOO_LARGE` (over 20 MB, `config.UPLOAD_MAX_BYTES`), `UPLOAD_NOT_FOUND`.

**Noticed, not changed (M-013's behaviour):** a row rejected for a missing date still adds its product to the catalogue (`PRODUCT_NEW`). The product was sold; the row just can't be placed in a week. Left as it is; flagged for review.

**Not in this task:** the upload screen (next, on M-002's i18n), the resolve queue (M-014/M-015), replaying resolutions on held files (M-016), who uploaded (M-007).

---

## D-027 — The resolve queue: product questions answered once, reversible, on record

**Decided:** 4 Dec 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-014 (API only, as cut in §7)

**What the client and Rania asked.** "Rania, and only Rania" decides; every decision is reversible, with who and when; "ask me a question, take the answer, remember it", not a settings page; "let me fix a name once"; and anything the system cannot resolve is "on the screen, named and counted" (ANSWERS.md §8, RANIA-MEETING.md).

**The queue shows everything waiting on a person** (`GET /queue`): all ten held codes, counted. Product questions are grouped by what one answer settles, with the rows, branches, the candidates the code suggests, and the amount that counts in the branch total but is missing from product figures. Every other held finding is listed per file and code, marked not yet answerable.

**Product questions are answered here; the rest with M-016.** Product questions are the bulk of the queue (block one keeps matching crude on purpose, §7.1) and only change product figures. VAT, a changed date format, an ambiguous table or unknown columns, and ambiguous row values all need the stored file read again with the answer, which is what M-016 (replay) does. Splitting there keeps each piece reviewable before 12 December.

**One answer, every row** (`POST /queue/products/answer`): «this spelling is that product», or «a product we did not have». The answer goes into the catalogue, and then **every open product question is asked again of the catalogue** with the same `Catalogue.match` that asked it at upload. There is no second copy of the matching rules to drift. One answer covers every spelling with the same comparison key (NN-5); a spelling with lost characters only itself (D-011); a name/code conflict only that pair. The answer also accepts the code the name arrived with: she saw it when she answered, and without it «a new product» would at once raise a name/code conflict and ask her again (found in testing). Later uploads match on their own (D-018).

**Reversible** (`POST /resolutions/{id}/reverse`): the answer leaves the catalogue, and the rows it decided become questions again: those it settled (their old finding reopens) and those later uploads matched through it (they get a new finding). Exactly one open question per row, tested. A product an answer created stays, because rows may point at it and products are never deleted; that spelling just no longer reaches it.

**On record, never deleted, never edited** (`GET /resolutions`). An answer is a row with who and when; a reversal is recorded on the same row, once. Triggers refuse delete, any edit, and un-reversing. A settled finding keeps the answer that settled it, so history survives a reversal.

**Who decided: free text until M-007.** Each answer carries `by` (required, not blank). M-007 replaces it with the signed-in user; the column stays.

**An answer and an upload never run at once** (the same advisory lock as D-026): both change the shared catalogue.

**A held file stays held.** Answering a row's product in a file that waits on VAT gives it its product, but it still counts nowhere until the file's own question is answered.

**New codes, both locales:** `QUESTION_NOT_OPEN` (409), `PRODUCT_NOT_FOUND` (404), `RESOLUTION_NOT_FOUND` (404), `RESOLUTION_ALREADY_REVERSED` (409), and `REQUEST_INVALID` (422), which replaces FastAPI's English validation sentence with a code and the field names (NN-6).

**Migration 4:** `resolutions`; `findings.resolution_id`; `row_results.product_spelling` and `product_code` (the name and code as validation read them, so an answer finds its rows). No downgrade.

**Changed after Imam's review of #16** (67 real files through the API):
- **A question is a spelling with the code its rows arrived with.** One spelling under several codes was one question whose number (487 rows) was not what its answer moved (33). Now each code is its own question, the answer names it by spelling and `product_code`, and it settles exactly that question's rows, returning `rows_settled`. The number beside a question is the number that moves. Rows of the same spelling under another code stay their own question, even where the catalogue would now match them: Rania answers what she sees.
- **Reversing never invents a product.** The reversal wrote a product id the tables did not have yet (a 500). Products are now saved before any row refers to them, in answers and in reversals, and a reversed spelling becomes a question again, with the product it was answered as for its candidate, instead of quietly becoming a new product.
- **A reversed answer is forgotten by the stored catalogue too.** Found while testing the above: saving merged the catalogue into the tables, so a reversed spelling stayed and the next upload matched by an answer nobody stood behind. Spellings, keys and codes are now written as they are.
- **`product_id` on the way out and in.** Candidates are `{product_id, name}`. The answer takes `product_id` or `new_product: true`, exactly one; a missing `product_id` is a `REQUEST_INVALID`, never read as «new».
- **Any unforeseen failure leaves as `INTERNAL_ERROR`**, a code with both translations, never Starlette's English text (NN-6).

**Revisit if:** Rania finds answering per spelling too slow on real volumes. Then a bulk answer («all these spellings are one product») is the next step, before any fuzzy matching.

---

## D-028 — A branch's VAT and a file's changed date format are answered once, and the file is read again

**Decided:** 4 Dec 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-016 (replay)

**What the real files need.** On the 67 files, the held questions that are not about products are: Qalqilya's pre-VAT amounts (6 files, D-021), Ramallah's change of date format (1 file, D-016), and one file whose headers we do not recognise. No row-level held question other than products occurs. M-016 answers the first two. The headers question, and row-level answers (an ambiguous amount, date or discount), stay listed and marked not answerable. They need a person to give a value or a column, not a yes, and nothing in the real files needs them yet.

**Two new kinds of answer, kept like product answers** (`resolutions.kind`): `vat` («add VAT at this rate to this branch's pre-VAT amounts», once per branch; the rate is suggested as 16% and may be changed) and `date_format` («this file's new way of writing dates is right», once per file). Each kind fills only its own columns (checked in the schema). Never deleted, never edited, reversed once, with who and when (migration 5).

**Answering reads the stored file again** (`POST /queue/vat/answer`, `POST /queue/date-format/answer`). The same `report_file` that read the file the first time reads its kept bytes again under the decisions now in force. Each row's amount and the figures it counts in are rewritten. Its raw rows, findings and products are not, and the catalogue is consulted, never changed. The held finding is settled by the answer, and a VAT answer adds `FILE_VAT_ADDED` to each file, pointing at the answer.

**Later files follow on their own.** The VAT decision is the branch's (`branches.vat_basis`), as in D-021. A later Qalqilya file gets VAT added and `FILE_VAT_ADDED`, also pointing at the answer.

**Taking an answer back** (`POST /resolutions/{id}/reverse`, the same as for products) reads again every file the answer touched, including later files that followed it. They are held again, with their amounts as they arrived. A later file that never had the question gets it now. The branch goes back to `excluded_held`. A file statement made by a reversed answer is no longer current. Each upload's file findings now say whether they are `current`.

**A file waiting on two answers counts after both.** Answering Qalqilya's VAT for a file whose dates also changed leaves it held until the dates are confirmed too.

**A file is its branch's, whatever its name.** The VAT decision and the date-format comparison now use the branch the file was stored under, not only the one its name says. A Qalqilya file named «week 47.csv» was not following Qalqilya's VAT decision before.

**Result on the 67 real files, through the API:**

| Step | Rows in totals | Branch totals (ILS) |
|---|---|---|
| Uploaded | 20,921 | the CLI figure, to the agora (the Jenin copy is counted once) |
| VAT answered for Qalqilya | 22,585 | D-021's figure exactly |
| Ramallah's date format confirmed | 23,080 | higher by Ramallah's held week |
| VAT answer taken back | 21,416 | the line above minus Qalqilya's, exactly |

**New codes, both locales:** `VAT_QUESTION_NOT_OPEN`, `DATE_FORMAT_QUESTION_NOT_OPEN` (409), `BRANCH_NOT_FOUND` (404).

**Revisit if:** a real file arrives with a row-level held question (an ambiguous amount or date). Then those answers come next, with the same replay.

---

## D-029 — The same sale in two files of one branch is counted once, and the schema holds it

**Decided:** 4 Dec 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-010

**What is a repeat.** A row of one file whose **every cell** is the same as a row in another file of the same branch, both with a transaction id. That is the same sale sent twice, for example a week re-sent after a correction. It follows D-013 within a file: the row is identified by its content, not its id. So:
- Salfit's id 1 next week, with another sale in it, is another sale.
- The same line in two branches is two sales.

**What happens.** The copy gets `TXN_DUPLICATE_IN_BRANCH`, **rejected**, with the file and line it repeats. It is kept and viewable (NN-7), and counted nowhere. Nothing needs a person: the two lines are identical, so either one gives the same figure.

**The lower upload id is the original, whichever file is read first.** This is the rule D-026 now follows for whole files (Imam's review of #15). When a file that arrived earlier is read later, the row already counted in the later file becomes the copy, at that moment.

**Without a transaction id, nothing is taken out.** Two teas at the same price on the same day, from a till that writes no id, are two identical lines and may be two sales. Nothing in the line tells them apart, and taking one out would under-report the branch with no visible symptom. 964 real rows have no id.

**In the schema, not only in Python.** Following Imam's argument on #15:
- the database fingerprints every raw row itself (`row_results.content_hash`, filled by a trigger from the immutable raw row);
- a partial unique index allows one counted row per branch and fingerprint, among rows with an id.

So a sale cannot be counted twice by any path: an upload, a file read again after an answer (M-016, which now also keeps such a copy out), or an UPDATE by hand.

**Result on the 67 real files:** no repeats across files. The only repeated content was Jenin's whole-file copy, which D-008 handles. Totals are unchanged at every step of the D-028 check. The rule guards a failure that has not happened yet, which is the one Rania described: right for a month, then one Sunday wrong and looking right.

**New code, both locales:** `TXN_DUPLICATE_IN_BRANCH`.

---

## D-030 — Two accounts in block one: Rania decides, Suha reads; every answer carries the signed-in name

**Decided:** 4 Dec 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-007 (block-one cut, PROJECT-PLAN §7.1)

**Roles.**
- `resolver` (Rania) uploads files, answers questions and takes answers back. The client: "Rania, and only Rania" (ANSWERS.md §8).
- `owner` (Suha) reads everything: branches, uploads, the queue and every answer. Trying to change something gets `AUTH_FORBIDDEN`, with her role.

The read-only guest she asked for ("the read-only one for showing people", ANSWERS.md §13) is the block-two cut. The role check in the schema is the one place to add it.

**Nothing is open without signing in** except `/health`. A request without a session gets `AUTH_REQUIRED` (401), a code like every other error (NN-6).

**Who decided is no longer typed.** The `by` field is gone from every request. An answer, a reversal and an upload are recorded under the signed-in user's username. This closes what Imam noted on #16: "Rania, and only Rania" was self-declared until now. A user is never deleted and never renamed (triggers), so a name on an answer always leads to a person. Someone who leaves is disabled, and their sessions stop at once. Who sent a file (`uploads.uploaded_by`) is kept with the file, like its name and branch.

**Passwords.**
- Hashed with scrypt from Python's standard library, at OWASP's minimum (N=2^17, r=8, p=1). No new dependency carries the most sensitive code. The stored hash names its parameters, so they can be raised later.
- A wrong username and a wrong password take the same work and get the same answer (`AUTH_INVALID`).
- Never in the repository (NN-11). Accounts are made with `make user USERNAME=… ROLE=… NAME=…`, which asks for the password in the terminal (at least 12 characters).

**Sessions.**
- A random 256-bit token in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie. The database stores only its SHA-256, so a copy of the database signs nobody in.
- A session lasts 14 days (`config.SESSION_DAYS`). Suha checks figures from her phone while travelling (ANSWERS.md §13), and a daily sign-in is how a password ends up on a sticky note.
- Signing out ends the session in the database, not only in the browser.
- Kept in PostgreSQL, which is already the only persistent state. The API stays stateless, so putting it online later does not mean rebuilding it (IMPACT.md).
- `MIRSAD_INSECURE_COOKIES=1` turns `Secure` off, for a local plain-http setup only.

**CSRF.** `SameSite=Lax` keeps the cookie off cross-site POSTs, and every change is a POST. A token-based defence, and limiting repeated sign-in attempts, go to the security review (M-026), before anything is hosted.

**Tests** sign in as synthetic `rania` and `suha` accounts with a password made for the run. The suite now takes about 60 seconds instead of 28, because scrypt is slow on purpose. The hash is computed once per run, but each test's sign-in still verifies one.

---

## D-031 — The data quality report is per week, and lists every file in the order to open it

**Decided:** 4 Dec 2026 · **By:** Amani, implemented with Claude Code · **Task:** M-017 (the report API; its screen comes with the frontend)

**What Rania asked.** "Tell me which file to open first", and anything the system cannot resolve "on the screen, named and counted" (RANIA-MEETING). A file is read on its own (D-026). A Sunday is eleven files, so the report is per week: `GET /reports/weeks/{start}`. `GET /reports/weeks` lists the weeks files have arrived for, and **every upload whose name gave no week**, so none drops out of sight.

**The order to open files**, most urgent first:

| Order | Label | What it means |
|---|---|---|
| 1 | `unread` | Not read yet, or the job failed |
| 2 | `unusable` | Read, but nothing in it could be used |
| 3 | `held` | Money out of the branch total until a person answers |
| 4 | `rejected` | Rows that cannot be used, each with its reason |
| 5 | `questions` | Rows in the branch total, waiting on a product answer |
| 6 | `warning` | Usable, but something needs a look |
| 7 | `clean` | Nothing to do |
| 8 | `copy` | Listed, counted once |

Within one step, the file with the most money missing from the totals comes first. Product questions come after rejected rows because block one is about branch totals (PROJECT-PLAN §7.1): a product question does not change a branch total.

**Every figure says what is missing from it**, in rows and in money: in the totals, held out of the totals, rejected, and in the totals but outside product figures. A row held only for its product is already in its branch total. Counting it as "held from totals" too was a mistake I made in the first version and caught on the real files: it made held money about ten times too large.

**The branches that sent nothing that week are named**, not left to be noticed as a gap in a chart.

**Only findings that still hold are shown.** An answered question is gone from the report, and a statement made by an answer that was taken back is gone too (M-016). An answer therefore moves its file down the list.

**How dates were read is said once per file** (`dates_inferred_rows`). It is not counted with the warnings that need a person, as D-016 asked to revisit. `rows_needing_a_look` leaves it out. In the week's codes it is marked `informational` and listed last.

**On the real files (week of 1 November):** Qalqilya first (held, waiting on VAT). Then nine files with rejected rows (29 rows between them). Then Rafidia, which has only product questions. No branch missing. 135 rows need a look, apart from 3,257 rows whose dates were inferred.

**New code, both locales:** `WEEK_NOT_FOUND` (404).

## D-032 — Rania's screens reach the API through the web server, and ship one task per PR

**Decided:** 4 Dec 2026 · **By:** the team, building the block-one screens

**The browser never calls the API directly.** It calls `/api/…` on the web server, which passes the request to the API (`API_URL`, read at run time) with only the cookie, the body and its type, and passes back the status, body and `Set-Cookie`. Pages drawn on the server call the API the same way, with the browser's cookie.

**Why:** one origin. The session cookie (D-030) stays first-party, HttpOnly and `SameSite=Lax` with no CORS rules to get wrong, and the API's port is never exposed. If the API cannot be reached, the browser gets `INTERNAL_ERROR` — a code, worded by the interface, never a proxy's English page (NN-6).

**Each screen ships under the task that owns it**, as its own stacked PR on the M-017 API branch, with M-002's i18n foundation merged in (#13 is not yet merged into the chain):

| Screen | Task |
|---|---|
| Sign in, sign out, who is signed in | M-007 |
| Upload a week's files | M-008 |
| The weekly data quality report | M-017 |
| The questions to answer | M-015 |

**Local note:** the cookie is `Secure`. Chrome and Firefox accept it on `http://localhost`; Safari does not, so a local Safari run needs `MIRSAD_INSECURE_COOKIES=1` on the API. Production is HTTPS (ADR-0002), where nothing changes.

## D-033 — A sale's day is the day on the branch's own clock

**Decided:** 4 Dec 2026 · **By:** the team, building M-033

**What was wrong:** when Excel stored a date as a date-time with a time of day (`2026-10-04 23:30`), the reader passed it on as `2026-10-04T23:30:00`, which no date rule recognised: the row was **rejected as an unreadable date**. None of the current real files has a time in a date cell (checked: 0 of every raw cell), but a till that starts writing one would have lost rows silently from its branch total.

**The rule (`domain/dates`, `TIME_ZONE = "Asia/Hebron"` in `config.py`):**

| The value | Its day | Why |
|---|---|---|
| `2026-11-01 23:30`, `01/11/2026 11:30 PM` | 1 November | No zone: the till's wall clock in the branch. Never converted |
| `2026-11-01T22:30:00Z` | **2 November** | UTC: half past midnight in Hebron (UTC+2 in winter, +3 in summer) |
| `2026-11-01 25:00` | not a date | A time that is not a time: the value is not trusted, not trimmed to its date |

The time itself is not kept: block one counts days, and the raw row keeps the value exactly as it arrived (NN-7). An ambiguous date keeps both readings, each moved to Hebron, for a person to choose (D-015 unchanged).

**One zone for all eleven branches.** They are all in Palestine. A branch in another zone would need its own setting; nothing assumes otherwise silently, because the zone is a named setting, not a literal in a date rule.

## D-034 — Tulkarem's hand-recorded weeks are shown, and never added to anything

**Decided:** 4 Dec 2026 · **By:** the team, building M-034 (carries out D-003)

**The marker is a branch-period** (`unverified_periods`, migration 0008): a span of a branch's sales no till recorded, with its reason (`hand_recorded`). It is never deleted; when the new till arrives the period is closed by setting `ends_on`, and later weeks count like any other.

**Tulkarem from 1 August 2026, open-ended.** The till died "in August" (RANIA-MEETING); the day was not given. The first of the month is the cautious reading: marking a verified week as unverified hides nothing, while the reverse would put a hand-typed figure into a ranking.

**What it changes now:**

| Where | What |
|---|---|
| A Tulkarem file in the period | Read and checked like any other: findings, held, rejected, its own branch total. Marked `unverified`, with a sentence on the file saying why |
| The week's combined figures | **Exclude it.** They are added up across branches, and a figure nobody can verify is not added to ones that can be. Its total is stated beside them, as hand-recorded and not verified |
| Its held and rejected money | Shown on its own file card, not in the week's held / rejected figures |
| A file with no week in its name | Placed by the day it arrived, on Hebron's calendar (D-033) |

**For later tasks:** M-018 aggregates and M-020 rankings read the same marker (`unverified_source()` in `repositories/uploads.py`) and must leave these rows out of every comparison and ranking; the indicative total appears only on the branch's own figure.

**Real files, week of 1 November:** branch totals without Tulkarem, and Tulkarem's stated beside them, together equal to the total before this change, to the agora.

## D-035 — Branch figures for any range: ranked only when whole, compared only when fair

**Decided:** 5 Dec 2026 · **By:** the team, building M-018

`GET /aggregates/branches?start=&end=` gives every branch's total for any range the client chooses ("a quarter, a season, since we opened the new branch", ANSWERS). The comparison is the same number of days just before, unless `compare_start` and `compare_end` name another. Product figures wait for block two (PROJECT-PLAN §7.1: the review is about branches).

**Every figure carries its completeness block** (IMPACT §3.1), for the period and for its comparison:

| Part | What it says |
|---|---|
| `outside_product` | In the total, not in product figures: the client's own sentence, "includes 34 rows with no product, worth ₪2,100" |
| `held` | Out of the total until a person answers |
| `rejected` | Out of everything; `rows_amount_unknown` because a rejected row's money may not be readable |
| `days` | Trading days (not Friday, not before the branch opened or after it closed), the ones **no usable file covers**, named, and the ones still to come |
| `files_unread` / `files_unusable` / `files_without_returns` | Files that arrived and gave nothing yet, or say the branch refunded nothing (the total may be too high) |
| `unverified` | The hand-recorded part (D-034) |

**A row whose date could not be read is placed by its file.** It may belong to any day the file covers, so it is stated for every range the file touches. Stating it twice is honest; leaving it out of both is not.

**Ranked only when whole.** A branch is left out of the ranking, and listed after it with the reason, when its figure is hand-recorded (`unverified`), it sent nothing usable (`no_figures`), a trading day has no file (`days_missing`), or money is held out of its total (`held`). Product questions do not stop a ranking: those rows are in the total already. Found on the real files: Qalqilya was tenth at ₪0, with its whole week waiting on the VAT answer. A branch at the bottom because of a broken file is the failure that nearly closed one.

**A change is given only when fair**, otherwise the reason: `unverified`, `not_open` (the branch opened inside the comparison period: no −100% against days it did not exist, IMPACT §3.4), `no_trading_days`, `days_missing`, `held`. A rate is given only against a positive figure. All branches together give a change only when every branch is whole on both sides.

**Not known yet, and the safe direction meanwhile.** Holidays (M-032), closures (M-031) and each branch's own trading week (M-030) are later tasks. Until then a holiday is a trading day with no file: the change is withheld, never computed against a missing day. Friday is closed everywhere (`CLOSED_WEEKDAYS` in configuration).

**New code, both locales:** `RANGE_INVALID` (400), a range that ends before it starts. The interface now shows `start`, `end` and `week` in an error as days.

**Real files, 1–7 November:** nine branches ranked, from Hebron down to Salfit, each compared with 25–31 October; Qalqilya held, Tulkarem unverified; the all-branches change withheld while Qalqilya's money is held.

## D-036 — The branches screen: what needs attention first, and each figure with what it is missing

**Decided:** 5 Dec 2026 · **By:** the team, building M-020 (block one: one screen, PROJECT-PLAN §7.1)

`/dashboard`, named «الفروع» / "Branches". Suha's first screen after signing in; Rania's stays the weekly report (M-017).

| Part | Why |
|---|---|
| **Any range**: two dates, plus three one-tap ranges ending with the latest week files arrived for (that week, four weeks, thirteen) | "Do not build the dashboard so that a week is baked into it" (ANSWERS). The address carries the range, so a view can be sent or kept |
| **Opens on the latest week that has begun**, on Hebron's calendar | A file named for a week still to come (found locally: `nablus-2026-12-26.csv`, uploaded on 4 December) is a mistake in its name; the first screen should not open on it |
| **All branches together** first, with the hand-recorded total beside it, never in it (D-034) | |
| **"Needs attention first"**: branches whose figure is not whole (held, days without a file, nothing usable), each with why | The question the screen must answer (PROJECT-PLAN M-020). These come before the ranking, not under it |
| **The ranking**: rank, total, a bar, the change or why it is withheld | A bar only for a ranked figure: a bar beside an incomplete one would be read as its size |
| **Every figure's completeness in its own block**, as sentences | "Do not put it behind a tap" (CLIENT-REPLY-002) |
| **Up, down: an arrow and a word**, colour as well, never colour alone | |

**Rejected lines are counted once each:** those with an amount ("2 lines rejected, worth ₪8"), and those without one ("1 line rejected with no readable amount"). Found on the real files: Jericho read "3 lines rejected, worth ₪0.00", which says the amount is known to be nothing.

**No chart in this task.** The ranked list is the shape the plan chose for the phone, and the `<Chart>` wrapper is M-019's. Custom comparison periods exist in the API (D-035) and are not offered on screen yet; the default, the same number of days before, is stated under the range.

**On a phone** the top bar's links take a row of their own: with a fourth link the page scrolled sideways at 375 px.

## D-037 — Every branch figure opens to the lines it came from, and they add up to it

**Decided:** 6 Dec 2026 · **By:** the team, building M-021 (AC-5)

`GET /aggregates/branches/{branch}/lines?start=&end=&part=&page=` and the screen `/dashboard/{branch}`. A branch's figure for a range has four parts a person can open: **counted** (`total`), **no product yet** (`outside_product`), **held**, **rejected**. On the branches screen the branch's name and total open the counted lines; each completeness sentence that is about lines (held, rejected, no product) opens those lines.

**The same conditions add the figure up and list its lines** (`PARTS` in `repositories/aggregates.py`), so the two cannot drift apart. Checked on the real files: every part of every branch, for one week and for five, **88 of 88 equal**, count and sum.

**Each line shows** its file and line number (where a person would look in the file, the header being line 1), its day and amount as read, why it is where it is, and **its cells exactly as they arrived**, beside the names its file gave them (NN-7). Empty cells are left out of that view; they are still stored.

**A line held for its file says so.** Qalqilya's lines are held for the VAT question, which is asked once of the file, not of each line; without this the held lines showed no reason at all (found on the real files). The file's held and rejected reasons come first on each of its lines, marked "for the whole file".

**A sum nobody could read is not ₪0.00.** When every rejected line has no readable amount (Jericho, 1–7 November), the screen says there is no sum to give, as D-036 does on the branches screen.

**A page is 100 lines** (`LINES_PAGE_SIZE`); the count and the sum always cover every line. Lines run by day, then file, then line; lines with no readable date come last.

**Not in this task:** opening the all-branches figure (it is the branches' figures added; each opens on its own), and a phone layout for the lines table, which scrolls inside its box at 375 px (the phone view is M-029, block two).

## D-038 — Each branch's trading week is data, and every figure states its hours

**Decided:** 6 Dec 2026 · **By:** the team, building M-030

**`trading_hours`** (migration 0009): one row per branch and weekday it opens, opening and closing time on the branch's own clock. A weekday with no row is closed; Friday has none anywhere. Seeded from CLIENT-REPLY-003 §2: 09:00–20:00 Saturday to Thursday, except Ramallah (Sunday from 12:00), Hebron (Thursday to 15:00), Qalqilya (to 19:00), Jericho (08:00–19:00) and Salfit (10:00–19:00). A change of hours closes the old row (`valid_to`) and adds a new one from its first day; rows are never deleted, so a past period keeps the hours it was traded in.

**Every figure's `days` now states `hours`** (what the branch was due to trade on its trading days) beside **`standard_hours`** (eleven a day, `STANDARD_DAY_HOURS`). The figure itself is never adjusted (PROJECT-PLAN §1.13: "Adjusting is not the remedy for a hidden handicap. Declaring is."). Showing the difference, and marking comparisons it makes unfair, is M-022's.

**A branch with no hours on record** trades every day but Friday at the standard day, flagged `hours_known: false`: an unknown is never shown as a shortfall, and never hides a missing file.

**Real files, 1–7 November:** Hebron 61 of 66 hours, Ramallah 63, Qalqilya 60, Salfit 54; Jericho 66 (shifted, not shorter); the rest 66. Exactly the client's table.

## D-039 — Holidays are data; a day nobody could trade on is not a missing day

**Decided:** 6 Dec 2026 · **By:** the team, building M-032

**`closed_days`** (migration 0010): days a branch did not trade, with why (`holiday` or `closure`) and a name as a person would say it. No branch: every branch. `every_year`: the same dates each year (a yearly span stays inside one year). Never deleted.

**Seeded with the one dated holiday:** Bethlehem, 24–26 December, every year (CLIENT-REPLY-003 §3). **Eid al-Fitr and Eid al-Adha are not seeded.** The client gave their length (four days each) but not their dates, which follow the moon and are announced locally; a date that only looks exact is the kind of figure this project refuses to invent. They are added as data when known (M-031 gives the way to add them). Neither Eid falls inside the files we hold (August to November 2026).

**A holiday or closure on record is not a trading day**, so it is neither a missing day nor part of the hours (D-038). Each figure's `days.closed` names the days and why, and the branches screen says so: "Closed for عيد الميلاد, 2 trading days, not counted as missing". A holiday not yet on record still counts as a day with no file: the comparison is withheld, never computed against it (D-035).

**Checked:** 20–26 December 2025, Bethlehem: four days with no file and two closed for Christmas (the 26th is a Friday), where before it showed six days missing.

## D-040 — A closure can be added weeks later, every figure redraws, and nothing is deleted

**Decided:** 6 Dec 2026 · **By:** the team, building M-031

"I need to be able to add a closure afterwards, sometimes weeks afterwards, and have the comparisons recalculate" (CLIENT-REPLY-002).

**`/closures`** («الإغلاقات» / "Closures"): add a holiday or closure for one branch or every branch, from a day to a day, with a name, optionally every year. `POST /closures`, `POST /closures/{id}/withdraw`, `GET /closures`.

**Recalculation is not a job.** Every figure is worked out from the record each time it is read (D-035), so a closure added in February redraws October's figures and comparisons on the next page load: its days stop being trading days, stop being "days without a file", and leave the hours (D-038, D-039).

**Nothing is deleted.** A closure entered by mistake is **withdrawn**: the row stays, with who withdrew it and when (migration 0011: `created_by`, `withdrawn_by`, `withdrawn_at`), and the figures stop reading it. The seeded Christmas shows "from the client's own letters" as its author.

**Either role may add or withdraw one** — a departure from D-030, where only Rania decides. A closure is a fact about the shop, not a judgement about the data, and Suha is the one who learns of it: "It happens, and it will happen again, and I do not get notice." Each is on record under the name of whoever added it.

**What it does not do yet.** Jenin's week in the tests still shows −90% after the closure is added, now with "closed 4 days for roads closed" beside it. Marking that comparison as unfair, hours against hours, is M-022.

**New codes, both locales:** `CLOSURE_NOT_FOUND` (404), `CLOSURE_ALREADY_WITHDRAWN` (409).

## D-041 — What makes a comparison unfair is said beside it; per hour sits beside the total, never instead

**Decided:** 6 Dec 2026 · **By:** the team, building M-022 (extended, PROJECT-PLAN §1.9, §1.13)

"When I look at a branch and see a drop, I need to know whether that branch is doing worse, or whether the comparison is unfair … say so on the chart, not underneath it" (ANSWERS §7).

**Every branch figure carries `markers`**, shown in blue directly under its change, before anything else:

| Marker | When | Says |
|---|---|---|
| `hours_differ` | The two periods had different hours (a closure, a holiday, a change of hours) | Hours now against before, and the change **per hour open** beside the change in total |
| `closed_days` | Days closed by a holiday or closure on record, in either period | How many, and in which period |
| `short_hours` | The branch's hours are below the standard 66 a week | Its hours, the standard, and the shortfall (Ramallah 4.55%, Hebron 7.58%, Qalqilya 9.09%, Salfit 18.18%) |

Jericho (08:00–19:00) carries none: shifted, not shorter.

**Both numbers, always.** Each block has `per_hour` (the total over the hours the branch was due to trade), each branch a `rank_per_hour` beside its `rank`, and each comparison a `change_per_hour` beside its `change`. The ranking stays by total: "Salfit genuinely sells less … and the absolute figure is what pays its rent" (§1.13). The screen shows the place per hour only when it differs from the place by total.

**Per hour only for a whole figure.** A branch not ranked (held, days missing, nothing usable, hand-recorded) shows no per-hour figure: ₪0.00 an hour for money waiting on an answer would mislead as the total would (found on the real files: Qalqilya).

**Jenin's closed week (tests):** −90% in total; open 22 hours against 66; per hour −70%. Still a fall, not a collapse, and the screen says which is which.

**Every branch together** names the branches with closed days in either period.

**Not seen on screen with the real files:** `hours_differ` and `closed_days`, since no closure is on record in the local copy. Both are covered by the API tests; adding one locally would leave a withdrawn row in the record for ever (D-040).

## D-042 — Every chart goes through `<Chart>`; only a whole figure is drawn as a value

**Decided:** 6 Dec 2026 · **By:** the team, building M-019 (the ADR-0001 §4.7 spike: one bar chart, one line chart)

**ECharts 5.6.0, as ADR-0001 chose**, imported in the browser only and drawn as SVG. No `echarts-for-react`: one dependency fewer, and the wrapper does what it would.

**The direction is decided once, in `src/charts/options.ts`**, and nowhere else (i18n-rtl.md "Charts"): in Arabic the category axis runs from the right (`inverse`), the value axis sits on the right, the label room is on the right, and the tooltip reads right to left and opens away from the reading start. The chart's own box is drawn left to right whatever the page's direction: ECharts lays text out as if it were, and an inherited `rtl` flipped every label a second time (found in the spike: the value labels ran over the bars). ECharts names physical sides, so the wrapper writes them as keys chosen by direction; the NN-2 style check still passes unchanged.

**Axis ticks are short** (`formatCompactCurrency`: ₪250K, «250 ألف ₪»); tooltips give the full amount. Axis days are short and carry no direction marks (`formatShortDate`), which a left-to-right axis scattered.

**Two charts:**

| Where | What | Drawn on the chart, not under it |
|---|---|---|
| Branches screen, above the ranking | Bars of the ranked branches' totals | A branch with fewer hours or closed days is blue, with why in the tooltip (D-041) |
| A branch's page | Its sales, each whole trading week the range touches (`GET /aggregates/branches/{branch}/weeks`) | A week with days closed is a hollow blue point |

**Only a whole figure is drawn as a value.** A week missing days, with money waiting on an answer, still running or hand-recorded is a gap, never a low point: Qalqilya's held weeks first drew as ₪0, a collapse that never happened. When no week is whole, the chart is not drawn and the page says why. The bars show only ranked branches, for the same reason (D-035).

**Weeks are whole, Saturday to Friday** (`weeks_covering`): a week cut off at the edge of a range would draw as a fall it never had.

**Evidence:** screenshots in both directions (branches bar chart; Nablus, 3 October to 7 November, line chart).

## D-043 — M-024 starts before block two, and the seed is a year of synthetic files fed through the real pipeline

**Decided:** 6 Dec 2026 · **By:** Amani, on the team's recommendation

**Started early.** PROJECT-PLAN §7 places M-024 to M-027 in block two (from 4 January, D-002). Every block-one task is already in a PR (#12 to #34) waiting for review, the seed is on the "never cut" list, and it gives the reviewer full screens without the client's files. Nothing in block one waits on it.

**`make seed`** (`python -m app.manage seed`): 52 weeks of files for the eleven branches, ending with the week of 28 November 2026, generated in `app/seed` and loaded **through the same store-then-read path as an upload** (`app/seed/load.py`), one at a time in the order they would arrive. Nothing is written around the pipeline, so the screens show what the pipeline made of them. Each file is stored as uploaded by `seed`, never by a person.

**Faults, per branch, as RANIA-MEETING lists them:** Ramallah's MM/DD-to-DD/MM change at a till update (17 October), and its numbers restarting; Hebron's Arabic-Indic digits in half the dates; Jenin's Windows-1256 with Arabic-Indic digits lost as "?", its discount column, a week sent twice byte for byte, and eleven days shut in October with no file for the week it was closed all week; Tulkarem's Word table from August; Qalqilya's pre-VAT amounts; Bethlehem's semicolon CSV named `.xls`, shut for Christmas 2025; Jericho's "5 Oct 2026" dates and RTN refunds; Salfit's two-digit years, opening in March. And across them: lines with no product (3%), no date or no amount, a line exported twice, a spelling the catalogue has not seen, a code on the wrong name.

**Synthetic only (NN-11):** thirty household products with invented prices, named as a shop would write them in Arabic and in English. Nothing is copied from a real file; the real exports were read only for their shapes (headers, date patterns, encodings).

**Deterministic:** the same seed makes the same bytes, Office files included (their internal dates are fixed), so a test can pin them.

**A fresh database only.** If any upload exists, seeding is refused: nothing is deleted to make room (NN-7). Accounts are not seeded; passwords never live in a file (`make user`).

**Measured:** 559 files and about 29,000 lines in 33 seconds. On first open: 145 product questions over 16,480 lines (Arabic and English names are never matched to each other, D-018, so the queue is large and honest), Qalqilya's VAT question on 52 files, Ramallah's date-format question, and the week of 28 November ranks nine branches with Qalqilya held and Tulkarem unverified.

## D-044 — The repository is public: the client's figures leave the documents, and a gate keeps them out

**Decided:** 6 Dec 2026 · **By:** the team, building M-026 (`docs/SECURITY-REVIEW.md`)

**Found:** the decisions log quoted the client's real totals as evidence — six weeks of branch totals, Qalqilya's held money, single-week branch totals — in a public repository. NN-11 says no real client data; a figure from her files is her data.

**Done here:**

- The amounts are removed from the log; each result is kept as a relation ("to the agora", "exactly twice the refunds", "together equal to the total before").
- **`scripts/check_public_repo.py`**, in CI and `make test`: fails on an amount of ten thousand or more, written with separators, with agorot or a currency mark, in any tracked Markdown file. Worked examples (the client's "worth ILS 2,100"), our own costs (hosting) and counts of rows pass.
- The seed's product names no longer match any of the client's (fourteen did); D-043's "nothing is copied" is now true, and checked.
- Three security fixes: failed sign-ins are limited (five per name, fifteen minutes; two scrypt checks at once); a zip that unpacks past 200 MB is refused unread; security headers on every page. ECharts goes from 5.6.0 to 6.1.0 for an XSS advisory.

**New codes, both locales:** `AUTH_TOO_MANY_ATTEMPTS` (429), `FILE_UNPACKS_TOO_LARGE` (rejected, file level).

**Not done, and not ours alone to decide** (SECURITY-REVIEW §3): the same figures remain in git history and in six PR descriptions; and 54 of the client's product spellings are test inputs. Rewriting public history needs a force-push, which NN-10 forbids without the owner's word.

**A correction to D-043:** it said nothing in the seed was copied from a real file. Fourteen product names matched hers; they are replaced in this change.

## D-045 — M-027 starts early, and the delivery is checked on a clean machine before anyone is handed it

**Decided:** 5 Dec 2026 · **By:** Amani, on the team's recommendation

**Started early**, as M-024 was (D-043): every block-one task is in a PR, and Rania is handed the system on 12 December. A guide she or Imam follows on the day should already have been followed once.

**Three documents:**

- `README.md`: what Mirsad is, `docker compose up`, the two accounts, the sample year, and where everything else is.
- `docs/DELIVERY.md`: the machine, installing, accounts, the weekly routine for each of them, backups, and a table of what goes wrong and why.
- `docs/ACCEPTANCE.md`: the nine acceptance criteria, each with how to see it on a clean machine and its task. **Not met in block one, said there:** AC-3's threshold (block one asks rather than scores, D-018; M-013's remainder) and AC-8's automated evidence (M-025). The brief holding the criteria's original wording is not in the repository; each is taken from ADR-0001 §2, and the brief wins where they differ.

**The run found three faults, fixed here:**

| Found | Why | Fix |
|---|---|---|
| `docker compose up` failed at `npm ci` on a clean machine (AC-1) | The ECharts change in #34 rewrote `package-lock.json` with npm 11, which leaves out a nested `@swc/helpers` that npm 10 (Node 22: CI and the image) requires. The same fault as afa3465. **CI's web job has failed on #34, #35 and #36 since**, unnoticed | The lock file written by npm 10 (eight lines). `make lock` does this in a Node 22 container, so it needs no second npm on the machine |
| The language switch dropped the page's query (AC-8) | It linked to the path alone. On a branch page, English opened on the default range, not the one chosen: the two directions showed different figures | `queryOf` keeps every query value; tested |
| «خصمنا عمود الخصم من 9 صفًا» | The count was outside a plural form | An ICU plural, in both locales |

**Fixed at its source too.** On Amani's word the lock-file fix went onto #34 itself and was merged up through #35, #36 and here.

**Behind it, a second fault the red CI had been hiding.** Once `npm ci` passed, one test failed on Node 22: an axis tick read «₪250.0K» there and «₪250K» on Node 26, where the tests were written. Node 22's number formatting keeps the shekel's two decimals as a floor under compact notation. The web image runs Node 22, so the delivered chart would have shown «.0» on every round tick. `minimumFractionDigits: 0` (M-019's `formatCompactCurrency`), fixed on #34 and merged up; the web suite passes on both Node versions.

**The lesson for the chain:** a red CI job that nobody opens hides the next fault behind the first. Each PR's checks are read before it is handed on.

**`make backup`** writes the whole database to `~/mirsad-backups`, outside the repository: a backup holds the client's real files (NN-11). A test pins where it writes.

**A test keeps the guides honest:** every `make` target and `app.manage` command they name exists, and every document they link to is there.

**Not covered by the run:** Safari and Firefox (a `Secure` cookie on plain `http://localhost`), a real file uploaded by hand, and restoring a backup on a second machine.

## D-046 — M-025: one happy path per locale, in a real browser, on every PR

**Decided:** 5 Dec 2026 · **By:** Amani, on the team's recommendation · **Task:** M-025

**Started early**, for the reason M-027's run gave: the language switch lost the chosen days, and only a person clicking through found it. A browser walking the same path on every PR finds the next one.

**The path, once in Arabic and once in English** (`e2e/happy-path.spec.ts`): Rania signs in, uploads a week's file, finds it in the weekly report, answers one product question and sees it on record under her name; Suha signs in, reads the branches, opens a branch to its chart and lines, and switches language, which must keep the branch and the days and mirror the page. A screenshot of each screen in each direction is kept: the AC-8 evidence. A test checks that things are where they should be; whether a screen *looks* right is still read by a person, from those screenshots.

**Against the real stack, never a stand-in.** `make e2e` starts its own empty stack (`mirsad-e2e`, ports 3100 / 8100 / 55100), runs, and removes it, so a developer's database is never touched. In CI the `docker compose up` job runs it on the stack it has just started, and keeps the screenshots with the run.

**Nothing written down.** The accounts are made for the run with a random password, through the same `manage` command a person uses (NN-11, D-030). The files uploaded are synthetic, from the seed generator, through a new command anyone can use to try an upload by hand: `manage sample-file <branch> <week>`.

**Labels come from the locale files**, so the test carries no copy of a string (NN-1).

**Its own folder (`e2e/`), with its own lock file**, written by npm 10 (D-045). Playwright stays out of the web image and out of vitest.

**Found while writing it:** over a range in which only one branch has sent its newest week, nothing is ranked and no chart is drawn. That is D-035 working, not a fault: the test reads the branches over the weeks every branch has sent.
