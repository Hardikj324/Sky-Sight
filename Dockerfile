# --- Single Stage Build (Simple & Reliable) ---
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies (build-time + runtime)
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install poetry
RUN pip install poetry

# Copy dependency files from root context
COPY pyproject.toml poetry.lock* ./

# Install dependencies directly into system Python (no venv)
RUN poetry config virtualenvs.create false \
    && poetry lock \
    && poetry install --no-root --only main

# Clean up build tools to reduce image size
RUN apt-get purge -y --auto-remove build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy backend code
COPY backend/ backend/

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Use Gunicorn with Uvicorn workers for production
CMD ["gunicorn", "-w", "4", "-k", "uvicorn.workers.UvicornWorker", "backend.main:app", "--bind", "0.0.0.0:8000"]
