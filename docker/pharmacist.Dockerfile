# Image chạy backend CarePulse kèm module dược sĩ (core/clinical_domains/pharmacy) trên Python 3.12, có GPU.
# Chỉ chứa thư viện, cài đúng uv.lock với mọi nhóm tuỳ chọn (giống CI). KHÔNG chứa code, dữ liệu hay .env:
# khi chạy thì mount repo vào /app. Ngữ cảnh build chỉ gồm pyproject.toml và uv.lock (pharmacist.Dockerfile.dockerignore).
#
#   docker build -f docker/pharmacist.Dockerfile -t carepulse-pharmacist:py3.12 .
#   docker run --rm --network none -v "<repo>:/app" carepulse-pharmacist:py3.12 python -m pytest tests -q -p no:cacheprovider
#
# torch trên PyPI (Linux) đã kèm CUDA: chạy BGE-M3 và reranker thì thêm --gpus all. Model tải về HF_HOME (/hf),
# nên mount một volume vào /hf để khỏi tải lại (khoảng 4,5 GB).
FROM python:3.12-slim

COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Môi trường ảo nằm ngoài /app để mount repo không che mất
ENV UV_PROJECT_ENVIRONMENT=/opt/venv UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never \
    PATH=/opt/venv/bin:$PATH PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 HF_HOME=/hf

WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --all-extras --no-install-project

EXPOSE 8000
CMD ["uvicorn", "backend.app.presentation.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
