# Security review and public-repository hygiene — M-026

**Date:** 6 December 2026 · **Scope:** the code on `task/M-026-security` (every block-one task, M-024 and this one), the git history of every branch, and the open pull requests. **Decision:** `DECISIONS.md` D-044.

The repository is **public** (`gh repo view`: `PUBLIC`). That sets the bar for the first half of this review.

---

## 1. Public-repository hygiene (NN-11)

| Check | Result |
|---|---|
| Secret files in any commit of any branch (`.env`, keys, certificates, `secrets.*`) | **None.** `.gitignore` covers them; nothing ever slipped past it |
| Strings that look like keys, tokens or passwords in any commit | **None** outside tests (which build a random password per run) |
| The client's files (`/data`) or any spreadsheet, CSV or Word file in any commit | **None** |
| **The client's figures written into documents** | **Found.** 17 lines of `DECISIONS.md` quoted real totals as evidence: branch totals for six weeks, Qalqilya's held money, single-week branch totals. **Removed here** (the result stays, the amount goes: "to the agora", "exactly twice the refunds"). A CI gate now refuses them: `scripts/check_public_repo.py` |
| **…the same figures in git history and in PR descriptions** | **Not fixable here.** They remain in earlier commits on every branch and in the descriptions of PRs #9, #10, #11, #23, #26 and #27. See §3 |
| **The client's product spellings** | **Found.** 54 of the 115 product spellings in her files appear in tracked files, mostly test inputs for Arabic normalisation and matching (they were built from the faults actually seen), and the skill's rule table. Low sensitivity (household goods), but they are hers. **Left in place, decision needed (§3).** The seed generator had 14 of them; **replaced here**, and checked: no seed name matches a real one, in either language, after normalisation |

## 2. The application

| Area | Finding | Done |
|---|---|---|
| Passwords | scrypt, N=2^17, r=8, p=1 (OWASP's minimum); parameters stored with the hash; a dummy hash for unknown names, so timing does not say who has an account | — |
| Sessions | 32-byte random token; only its hash is stored; HttpOnly, Secure, SameSite=Lax cookie; 14 days; revoked on sign-out | — |
| Cross-site requests | SameSite=Lax keeps the cookie off cross-site POSTs, uploads included; the API has no CORS, and the browser reaches it only through the web server (D-032) | — |
| **Guessing passwords** | **No limit.** And each guess holds 128 MiB of scrypt, so a flood of guesses could also exhaust memory | **Fixed:** five wrong passwords lock that name for 15 minutes, before any password work, the same for a name with no account (`AUTH_TOO_MANY_ATTEMPTS`, 429); at most two scrypt checks run at once |
| **Uploads: zip bombs** | An xlsx or docx is a zip; the 20 MB upload limit says nothing about what it unpacks to | **Fixed:** a zip that says it unpacks past 200 MB is refused unread, from its directory alone (`FILE_UNPACKS_TOO_LARGE`), and kept (NN-7) |
| Uploads: other | Size limit before reading; format sniffed from content, not the extension; one file read at a time | — |
| SQL | Every query through SQLAlchemy with bound values; no SQL built from strings | — |
| Output | React escapes; no raw HTML; the one chart tooltip that writes HTML escapes every value it is given | — |
| Errors | The API answers with codes only; an unforeseen error is `INTERNAL_ERROR`, logged on the server, nothing of it sent | — |
| **Response headers** | None: the pages could be framed by another site | **Fixed:** `frame-ancestors 'none'`, `X-Frame-Options: DENY`, `nosniff`, `Referrer-Policy: same-origin`, a `Permissions-Policy`, and no `X-Powered-By`. Not a full Content-Security-Policy: Next's inline scripts would need a nonce per request (block two) |
| **Dependencies** | `npm audit`: **ECharts 5.6.0** (added in M-019) has an XSS advisory (GHSA-fgmj-fm8m-jvvx) | **Fixed:** ECharts **6.1.0**; charts checked in the browser, unchanged |
| Dependencies | `npm audit`: PostCSS inside Next 15 (high, build time only: it processes our own stylesheet, never a user's) | **Accepted for now.** The fix is Next 16, a major upgrade; recorded for block two |
| Local setup | Compose's database password `mirsad-local` is a local default; production reads it from the environment (ADR-0002) | — |

## 3. What needs a decision, and by whom

1. **The figures already published.** They are in the history of a public repository and in six PR descriptions. Removing them from history means rewriting it and force-pushing every branch, which NN-10 forbids without the owner's word, and which breaks every open PR. The choices: (a) make the repository private until the history is rewritten once, at merge time; (b) rewrite now; (c) accept them as published. **For Imam and the client** — it is her data.
2. **The PR descriptions** (#9, #10, #11, #23, #26, #27): editing them is quick and outward-facing. **Amani's call.**
3. **The product spellings in tests.** Replacing them with invented spellings that carry the same faults keeps every test's meaning. Half a day, best done in block two. **For Imam**, as reviewer of those tests.
