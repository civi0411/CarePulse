.PHONY: setup test graph seed up down lint hooks api fe-install fe-dev fe-build voice-setup voice voice-test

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


# ClinLoop · khối thu nhận giọng nói (VoiceForm, thư mục voiceform/): dịch vụ riêng cổng 8090, Vite proxy /vf → 8090.
# Chạy không tốn phí, không gọi OpenAI: rule extractor, không ASR. Chỉ dữ liệu giả lập MOCK_.
voice-setup:
	cd voiceform && uv venv --python 3.12 && uv pip install -r requirements.txt

voice:
	cd voiceform && V2T_PROVIDER=local EXTRACTOR_MODE=rules ASR_MODEL= V2T_SYNTHETIC_ONLY=true uv run --no-project uvicorn src.v2t.api.app:create_default_app --factory --host 127.0.0.1 --port 8090

voice-test:
	cd voiceform && uv run --no-project pytest -q
