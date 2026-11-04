.DEFAULT_GOAL := help
UV ?= uv

.PHONY: help setup check-contracts test-checks lint-backend test-backend lint-web test-web build-web codegen-types codegen-check lock-check check-infra check-tdd ci run-api run-web mutation-backend mutation-web

help:
	@echo 'setup             Install locked Python and npm dependencies'
	@echo 'ci                Check contracts, locks, tests, types, build and infrastructure'
	@echo 'check-contracts   Compare env keys, error codes and ADR index'
	@echo 'test-checks       Test drift detectors with intentionally broken fixtures'
	@echo 'codegen-types     Generate TypeScript from the backend OpenAPI schema'
	@echo 'codegen-check     Compare regenerated types without changing the source file'
	@echo 'lock-check        Detect dependency/lock drift without rewriting lock files'
	@echo 'check-tdd BASE=x  Require test changes with implementation changes'
	@echo 'run-api/run-web   Start the API or frontend development server'
	@echo 'mutation-backend/mutation-web  Run optional mutation testing'

setup:
	$(UV) sync --project backend --locked --python python3
	npm --prefix web ci

check-contracts:
	python3 scripts/check_contracts.py

test-checks:
	python3 -m unittest discover -s tests -v

lint-backend:
	$(UV) run --directory backend --no-sync ruff check app tests
	$(UV) run --directory backend --no-sync ruff format --check app tests

test-backend:
	$(UV) run --directory backend --no-sync pytest

lint-web:
	npm --prefix web run lint

test-web:
	npm --prefix web test

build-web:
	npm --prefix web run build

codegen-types:
	bash scripts/codegen-types.sh web/src/api/generated.ts

codegen-check:
	bash scripts/codegen-types.sh --check

lock-check:
	python3 scripts/check-locks.py

check-infra:
	tofu -chdir=infra fmt -check -recursive
	tofu -chdir=infra init -backend=false -input=false
	tofu -chdir=infra validate
	tofu -chdir=infra test

check-tdd:
	@test -n "$(BASE)" || (echo 'Specify BASE=<git-ref>' >&2; exit 1)
	python3 scripts/check_tdd.py --base "$(BASE)"

ci: check-contracts test-checks lock-check lint-backend test-backend lint-web test-web codegen-check build-web check-infra

run-api:
	$(UV) run --directory backend --no-sync uvicorn app.main:create_app --factory --reload --host 127.0.0.1

run-web:
	npm --prefix web run dev -- --host 127.0.0.1

mutation-backend:
	cd backend && $(UV) run --no-sync mutmut run --max-children 2

mutation-web:
	npm --prefix web run mutation
