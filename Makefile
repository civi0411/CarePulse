.PHONY: setup test graph seed up down lint hooks api fe-install fe-dev fe-build

setup:
	uv sync --all-extras
	cd frontend && npm install

test:
	uv run pytest tests/ -v

graph:
	uv run scripts/build_knowledge_graph.py

seed:
	uv run scripts/seed_golden_patient.py

hooks:
	git config core.hooksPath .githooks

api:
	uv run uvicorn backend.app.presentation.main:app --reload --port 8000

fe-dev:
	cd frontend && npm run dev

fe-build:
	cd frontend && npm run build

up:
	docker compose up -d

down:
	docker compose down

lint:
	uv run ruff check .
	uv run black --check .

