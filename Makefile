.PHONY: setup install up down dev-api dev-web migrate seed test test-api test-web lint build types check load

setup install:
	python scripts/setup.py
up:
	docker compose up --build
down:
	docker compose down -v
dev-api:
	cd backend && uvicorn app.main:app --reload
dev-web:
	npm run dev -w frontend
migrate:
	cd backend && alembic upgrade head
seed:
	cd backend && python -m app.infrastructure.seed
test:
	python tests/run_all.py
test-api:
	python tests/run_all.py --only api
test-web:
	python tests/run_all.py --only web
lint:
	python tests/run_all.py --only lint
build:
	python tests/run_all.py --only build
types:
	cd backend && python -m app.export_contracts
	cd frontend && npx openapi-typescript ../shared/openapi.json -o ../shared/api-types.ts
check: test
load:
	python tests/run_all.py --only load
