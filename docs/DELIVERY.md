# Delivery guide

How to install Mirsad on a machine, give Rania and Suha their accounts, run the weekly routine, keep the data safe, and recognise when something is wrong. Task M-027.

Everything here was carried out on a clean copy of the repository. §7 records that run, including what failed in it.

---

## 1. What the machine needs

| | |
|---|---|
| Software | Docker (Docker Desktop on a Mac or Windows; Docker Engine with the Compose plugin on Linux). Nothing else is installed on the machine itself |
| Memory | 4 GB free. Each sign-in uses 128 MB for a moment (that is what makes a stolen password file slow to crack), and at most two are worked out at once |
| Disk | About 3 GB for the images; the database grows by a few MB a week |
| Network | None after the first build. The stack listens on this machine only (`127.0.0.1`); nothing is reachable from another computer |
| Browser | A current Chrome or Edge (checked). Others: see §6 |

**Not hosted yet.** Block one runs on one machine. Putting it online is priced in `ADR-0002` and needs the open items in `SECURITY-REVIEW.md` §4 first.

---

## 2. Install

```bash
git clone https://github.com/amani-qurai/Mirsad-Project.git
```

```bash
cd Mirsad-Project
```

```bash
docker compose up --build -d --wait
```

(`make up` is the same, where `make` is installed.)

The first build takes a few minutes. When it returns, three containers are running: `db` (PostgreSQL 16), `api` (FastAPI) and `web` (Next.js). The database schema is created on the first start and brought up to date on every later one.

Check:

| Open | Expect |
|---|---|
| http://localhost:8000/health | `{"status":"ok"}` |
| http://localhost:3000 | The sign-in page, in Arabic |

If a port is already in use, choose another before starting, for example `WEB_PORT=3001 API_PORT=8001 DB_PORT=55432 docker compose up --build -d --wait`, and open that port instead.

---

## 3. Accounts

There are two roles in block one (D-030):

| Role | Who | Can |
|---|---|---|
| `resolver` | Rania | Upload files, answer questions, take an answer back, record closures |
| `owner` | Suha | Read everything: branches, the weekly report, every question and answer, every upload; record closures |

The read-only guest for showing people is block two.

Create each account once, from the repository folder:

```bash
docker compose exec api python -m app.manage create-user rania --role resolver --name "رانيا"
```

```bash
docker compose exec api python -m app.manage create-user suha --role owner --name "سهى"
```

Each asks for the password twice, in the terminal; it is never written to a file. At least 12 characters. The person types it themselves, or it is handed over in person, never by message.

**A forgotten password:**

```bash
docker compose exec api python -m app.manage set-password rania
```

**Five wrong passwords** lock that name for 15 minutes (`AUTH_TOO_MANY_ATTEMPTS`). Waiting is the only way through; this is on purpose.

A sign-in lasts 14 days on that browser. **Sign out** ends it at once.

Usernames are never deleted or renamed: every answer is recorded under the name of the person who gave it.

---

## 4. The weekly routine

### Rania, on Sunday

1. **Upload files.** Choose the week's files, several at once, and upload. A file named like `nablus-2026-11-14.csv` gives its own branch and week; choose a branch only for a file whose name does not say. Each file is kept the moment it arrives and read in the background, one at a time. Any format the branches send is accepted: Excel, CSV in any of the three encodings, CSV named `.xls`, a Word table.
2. **Weekly report.** Every week, newest first. A week opens to its files in the order to look at them: files waiting on a decision first, then files with rejected lines, then files with product questions. Each says what is missing from its branch's total, and why.
3. **Questions.** Every spelling the system could not match is asked once, with a suggestion where it has one. One answer covers every line with that spelling, in this file and in every later one. An answer can be taken back; who answered and when stays on record.
4. Back to the weekly report: a file's held lines drop as the questions are answered.

**What never happens:** a line is never deleted. A rejected line stays viewable with its reason. A held line is never guessed: it waits for an answer and is counted out loud until then.

### Suha, any time

1. **Branches.** Each branch's total for the range she picks, with what it is missing: lines waiting on a question, lines rejected, days with no file, closed days, fewer hours. A branch is ranked only when its figure is whole, and a change is given only when the comparison is fair.
2. Any figure opens to the lines it came from, each exactly as it arrived in its file. The lines add up to the figure. This is also where rejected lines are read, each with its reason: the weekly report counts them, a branch's figure lists them.
3. **Closures.** A day a branch was shut (a strike, a closure, a holiday not on the calendar) can be recorded weeks later. Every figure redraws; nothing is deleted. A closure recorded by mistake is withdrawn, with who and when.

**For Rania and Suha themselves:** `docs/GUIDE-AR.md`, in Arabic, with the screens' own words. Hand it over with their accounts.

### Language

The switch at the top changes between Arabic and English. The whole page mirrors, charts included. Numbers are always written in Western digits (D-024).

---

## 5. Keep the data safe

**Back up every week, after the uploads.** The whole database, in one file:

```bash
make backup
```

It writes `~/mirsad-backups/mirsad-<date>.dump`. Without `make`:

```bash
docker compose exec -T db pg_dump -U mirsad -d mirsad --format=custom > mirsad-backup.dump
```

**A backup holds the client's real files.** Keep it on this machine or on the client's own drive. Never in the repository, never in a chat, never in a shared folder.

**Restore**, onto a stack with an empty database:

```bash
docker compose exec -T db pg_restore -U mirsad -d mirsad --no-owner < ~/mirsad-backups/mirsad-2026-12-13-2100.dump
```

**What deletes the data.** `docker compose down` keeps it. Only `docker compose down -v` (the `-v`) or removing the `db-data` volume in Docker Desktop deletes the database. Neither is ever part of the routine.

---

## 6. When something goes wrong

| What you see | Why, and what to do |
|---|---|
| `docker compose up` fails at `npm ci` | The lock file was written by a newer npm than the image uses. Run `make lock`, commit the change, start again. Found on this run (§7) |
| `port is already allocated` | Another program uses 3000, 8000 or 5432. Start with other ports (§2) |
| The sign-in page returns to itself with no error | The browser did not keep the session cookie. It is marked `Secure`, and on plain `http://localhost` Chromium browsers keep it (checked on this run); Safari's engine (WebKit) does not: checked on 7 Dec 2026. Use Chrome, Edge or Firefox on this machine, or set `MIRSAD_INSECURE_COOKIES=1` on the API for a local Safari run. Never on a hosted site. Once hosted, the site is HTTPS and this goes away |
| "Too many attempts" | Five wrong passwords for that name. Wait 15 minutes, or set a new password (§3) |
| A file is "being read" for more than a minute | Files are read one at a time. A large week is about 2,500 lines and takes seconds. If it stays, `docker compose logs api` shows why; restarting the stack reads it again from the start |
| A file is refused as too large | Over 20 MB, or an Excel/Word file that unpacks past 200 MB. No branch export comes close; it is not a sales file |
| A branch is not ranked | Its figure is not whole: a question is unanswered, a day has no file, or it is hand-recorded (Tulkarem). The page says which |
| Seeding says the database is not empty | Seeding only fills an empty database (sample data and real files must never mix) |

Logs: `docker compose logs api` and `docker compose logs web`.

**To check a machine end to end**, where Node 22 is installed: `make e2e`. It starts its own empty stack on other ports, signs in as both roles with a password made for the run, uploads a synthetic week in each language, and removes the stack afterwards. The data on the machine is not touched.

**To try an upload by hand** without a real branch file: `docker compose exec -T api python -m app.manage sample-file nablus 2026-11-28 > nablus-2026-11-28.xlsx` writes one synthetic week for that branch.

---

## 7. The clean-machine run

The steps above were run on a fresh clone of the branch, into empty Docker volumes, on other ports so nothing already on the machine was reused.

**Run on 5 December 2026**, on a Mac with Docker Desktop: a fresh clone of the M-026 branch, empty volumes, ports 3001 / 8001 / 55433.

| Step | Result |
|---|---|
| `docker compose up --build -d --wait` | **Failed** at `npm ci` in the web image: the lock file had been written by npm 11 (D-045). CI had been failing on the same step since #34 and nobody had looked. Fixed with `make lock`; the second build passed in 1 minute 35 seconds |
| `/health`, then the web page | `{"status":"ok"}`; the sign-in page, in Arabic |
| Two accounts | Created from the terminal, as §3 |
| Sample year (`seed`) | 559 files in 28 seconds |
| Sign in as rania (Chromium, plain http) | Kept signed in; opened on the weekly report |
| Weekly report, 28 November | 11 files, in the order to look at them; Qalqilya's VAT question first |
| Branches, the same week | Nine ranked; Qalqilya held, Tulkarem hand-recorded and left out |
| Hebron's rejected amount | Two lines, each with its reason and its cells as they arrived; one date written in Arabic-Indic digits, read correctly |
| One product answer, then taken back | The answer settled its spelling in every branch and week; taking it back reopened its lines and kept the answer on record as taken back, both under rania. (The first click landed on the question below the intended one, because the page had moved: what taking an answer back is for) |
| Language switch on a branch page | **Lost the chosen range**: English opened on a different period from the Arabic page (D-045). Fixed; after the fix both languages show the same range and the same figure, mirrored, the chart included |
| Arabic text | «خصمنا عمود الخصم من 9 صفًا» did not agree with its number (D-045). Fixed |
| CI, once the lock file was fixed | One test failed on Node 22: axis money read «₪250.0K», not «₪250K», and the image runs Node 22 (D-045). Fixed |

Checked on 7 Dec 2026, after that run: the happy path in Firefox (passes, both locales); in WebKit, the engine Safari uses (passes in both locales **only** with `MIRSAD_INSECURE_COOKIES=1` on the API, because it refuses a `Secure` cookie on plain `http://localhost`); and a backup restored onto an empty database in a second stack (every table's row count and the migration version match, and the API starts on it). Not checked: Safari itself (the real app, not its engine), a real branch file uploaded by hand (the seed goes through the same path), and a restore on a physically second machine.
