.PHONY: dev up down migrate seed test lint fmt build

up:
	docker compose up -d --build

up-db:
	docker compose up -d postgres

down:
	docker compose down

migrate:
	cd backend && uv run alembic upgrade head

seed:
	cd backend && uv run argus seed

dev:
	@echo "Run these in separate terminals:"
	@echo "  cd backend && uv run argus index"
	@echo "  cd backend && uv run argus api"
	@echo "  cd web && pnpm dev"

test:
	cd backend && uv run pytest
	cd web && pnpm test

lint:
	cd backend && uv run ruff check . && uv run mypy src
	cd web && pnpm lint && pnpm typecheck

fmt:
	cd backend && uv run ruff format .
	cd web && pnpm format

build:
	cd backend && docker build -t argus-backend .
	cd web && pnpm build
