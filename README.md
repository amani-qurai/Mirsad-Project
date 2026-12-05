# Mirsad

Weekly branch-export ingestion for Nakheel Retail that is honest about its own gaps.

Eleven shops send a sales file every week. The files disagree with each other: different headers, three date formats, Arabic-Indic digits, the same product written four ways. Mirsad reads every one of them and keeps every line exactly as it arrived. Each line is used, held for a person's answer, or rejected with a reason. Every figure on the dashboard says what it is missing and opens to the lines it came from.

> *"I would much rather read 'we could not match these fourteen rows' than look at a beautiful chart built on data nobody checked."* (the owner)

## Run it

Needs [Docker](https://docs.docker.com/get-docker/) (Docker Desktop on a Mac or Windows) and nothing else.

```bash
make up
```

If `make` is not installed, run `docker compose up --build -d --wait`. It does the same thing.

| | |
|---|---|
| Web | http://localhost:3000 |
| API health | http://localhost:8000/health |

The first build takes a few minutes; later starts take seconds. The database schema is brought up to date on every start. `make down` stops the stack and keeps the data.

If a port is taken, set `DB_PORT`, `API_PORT` or `WEB_PORT` first, e.g. `WEB_PORT=3001 make up`.

### Accounts

Nothing opens without signing in, and no account or password ships in the repository. Make the two accounts once, after `make up`:

```bash
docker compose exec api python -m app.manage create-user rania --role resolver --name "رانيا"
```

```bash
docker compose exec api python -m app.manage create-user suha --role owner --name "سهى"
```

Each asks for a password of at least 12 characters. `resolver` uploads files and answers questions; `owner` reads everything.

### A year of sample data

To see full screens without real files, load a year of synthetic branch files into the **empty** database. It takes under a minute:

```bash
docker compose exec api python -m app.manage seed
```

Every file goes through the same pipeline as an upload, so the report, the questions and the dashboard show what the pipeline made of them. Seeding is refused once any file has been uploaded: nothing is ever deleted to make room.

## Documents

| Read | For |
|---|---|
| [`docs/GUIDE-AR.md`](docs/GUIDE-AR.md) | **For Rania and Suha, in Arabic:** signing in, the weekly routine, reading a figure, and what warning, held and rejected mean |
| [`docs/DELIVERY.md`](docs/DELIVERY.md) | Installing, accounts, the weekly routine, backups, updates, and what to do when something goes wrong |
| [`docs/ACCEPTANCE.md`](docs/ACCEPTANCE.md) | The nine acceptance criteria, how to see each one on a clean machine, and which are not yet met |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Every decision since the client thread closed, with its reason |
| [`docs/SECURITY-REVIEW.md`](docs/SECURITY-REVIEW.md) | What was checked before anything is hosted, and what is still open |
| [`CLAUDE.md`](CLAUDE.md) | The rules for anyone writing code here: the eleven non-negotiables and the layering |

## Develop

Needs Python 3.12, Node 22 (npm 10) and Docker for the database.

```bash
python3.12 -m venv .venv
make install
make up
make test
```

`make e2e` runs one happy path per locale in a real browser (Playwright), on a separate empty stack it starts and removes; screenshots of every screen in both directions land in `e2e/test-results`. CI runs it on every PR.

`make help` lists every target. Contributors read `CLAUDE.md` first.

**The lock file is npm 10's.** CI and the Docker image install with npm 10 (Node 22), which refuses a `package-lock.json` written by npm 11. After changing a dependency, run `make lock`; it rewrites the lock file with npm 10 in a container.
