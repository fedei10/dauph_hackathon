# Run from backend/. Dev database settings come from .env; tests never use them.
.PHONY: install run migrate migration seed test-db test lint

install:            ## install dependencies into .venv with uv
	uv sync

run:                ## dev server on :8000 (docs at /docs)
	uv run uvicorn app.main:app --reload --no-access-log  # kelma.access logs requests with route, duration, reason

migrate:            ## apply migrations to the database in .env
	uv run alembic upgrade head

migration:          ## autogenerate a migration: make migration m="add x"
	uv run alembic revision --autogenerate -m "$(m)"

seed:               ## idempotent synthetic data: make seed [clerk=user_xxx]
	uv run python -m scripts.seed $(if $(clerk),--clerk-user-id $(clerk))

test-db:            ## start the local test Postgres (port 55432, db kelma_test)
	docker start kelma-test-db 2>/dev/null || docker run -d --name kelma-test-db \
		-e POSTGRES_USER=kelma -e POSTGRES_PASSWORD=kelma -e POSTGRES_DB=kelma_test \
		-p 127.0.0.1:55432:5432 postgres:17-alpine

test:               ## run the suite against the separate test database
	uv run pytest -q

lint:
	uv run ruff check app scripts tests alembic
