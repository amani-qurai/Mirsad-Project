# Mirsad — shared commands for both halves of the repo (ADR-0001 §8).
# Run `make help` for the list.

PYTHON ?= .venv/bin/python
# The Compose database, for migrations and the schema tests (tests/db) run from this machine.
DATABASE_URL ?= postgresql://mirsad:$(or $(POSTGRES_PASSWORD),mirsad-local)@127.0.0.1:$(or $(DB_PORT),5432)/mirsad
export DATABASE_URL

.DEFAULT_GOAL := help
.PHONY: help up down logs ps install lock migrate user seed e2e backup test test-api test-web check-locales check-public typecheck build ci

help: ## List the targets
	@grep -E '^[a-z0-9-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-14s %s\n", $$1, $$2}'

up: ## Build and start db, api and web
	docker compose up --build -d --wait

down: ## Stop the stack (the database volume is kept)
	docker compose down

logs: ## Follow the stack's logs
	docker compose logs -f

ps: ## Show the stack's containers
	docker compose ps

install: ## Install backend and web dependencies locally
	$(PYTHON) -m pip install -e 'backend[dev]'
	cd frontend && npm ci

lock: ## Rewrite frontend/package-lock.json with npm 10, as CI and the image install it
	docker run --rm -v "$(CURDIR)/frontend:/app" -w /app node:22-alpine \
	  sh -c 'npm install --package-lock-only --ignore-scripts --no-audit --no-fund && npm ci --dry-run >/dev/null'

migrate: ## Bring the database schema up to date (Alembic)
	cd backend && ../$(PYTHON) -m alembic upgrade head

user: ## Create an account: make user USERNAME=rania ROLE=resolver NAME="رانيا" (asks for the password)
	cd backend && ../$(PYTHON) -m app.manage create-user $(USERNAME) --role $(ROLE) --name "$(NAME)"

seed: ## Load a year of synthetic branch files into an empty database (M-024)
	cd backend && ../$(PYTHON) -m app.manage seed

# End to end (M-025): its own stack, empty, on its own ports, removed afterwards, so a
# developer's database is never touched. Needs Docker and Node 22.
E2E := COMPOSE_PROJECT_NAME=mirsad-e2e DB_PORT=55100 API_PORT=8100 WEB_PORT=3100

e2e: ## One happy path per locale in a real browser, on a fresh stack; screenshots in e2e/test-results
	$(E2E) docker compose up --build -d --wait
	cd e2e && npm ci --no-audit --no-fund && npx playwright install chromium
	cd e2e && $(E2E) E2E_BASE_URL=http://localhost:3100 npx playwright test; status=$$?; \
	  cd .. && $(E2E) docker compose down -v; exit $$status

# Outside the repository on purpose: a backup holds the client's real files (NN-11).
BACKUP_DIR ?= $(HOME)/mirsad-backups

backup: ## Copy the whole database to BACKUP_DIR (~/mirsad-backups), one dated file; the stack must be up
	mkdir -p "$(BACKUP_DIR)"
	docker compose exec -T db pg_dump -U mirsad -d mirsad --format=custom > "$(BACKUP_DIR)/mirsad-$$(date +%Y-%m-%d-%H%M).dump"
	@ls -lh "$(BACKUP_DIR)" | tail -1

test: test-api test-web check-locales check-public ## Run every test

test-api: ## Backend tests (the schema tests need `make up` or a running db)
	cd backend && ../$(PYTHON) -m pytest -q

test-web: ## Web tests
	cd frontend && npm test

check-locales: ## ar.json and en.json carry the same keys (NN-1)
	$(PYTHON) scripts/check_locale_parity.py

check-public: ## No figure that looks like the client's money in a document (NN-11)
	$(PYTHON) scripts/check_public_repo.py

typecheck: ## TypeScript check
	cd frontend && npm run -s typecheck

build: ## Build the web app
	cd frontend && npm run -s build

ci: test typecheck build ## What CI runs, minus the Docker job
