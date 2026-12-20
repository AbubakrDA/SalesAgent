# SalesAgent Dockerfile for API service
FROM python:3.12-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /bin/

# Copy dependency files
COPY pyproject.toml uv.lock ./

# Install dependencies
RUN uv sync --frozen --no-cache

# Copy application code
COPY apps/api/src ./apps/api/src
COPY alembic.ini ./alembic.ini
COPY infra/migrations ./infra/migrations

# Expose API port
EXPOSE 8000

# Run the API
CMD ["uv", "run", "uvicorn", "apps.api.src.salesagent.main:app", "--host", "0.0.0.0", "--port", "8000"]
