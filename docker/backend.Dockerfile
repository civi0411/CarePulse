FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    curl \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install uv package manager
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy dependency definition
COPY pyproject.toml .

# Install Python packages
RUN uv pip install --system -e .

# Copy application code
COPY . .

EXPOSE 8000

CMD ["uvicorn", "backend.app.presentation.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

