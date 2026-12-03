# syntax=docker/dockerfile:1
# =============================================================================
# Stage 1: Dependency Builder
# =============================================================================
FROM python:3.11-slim-bookworm AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --upgrade pip setuptools wheel && \
    pip install -r requirements.txt

# =============================================================================
# Stage 2: Minimal Non-Root Production Runtime
# =============================================================================
FROM python:3.11-slim-bookworm AS runtime

LABEL org.opencontainers.image.title="mini-RAG API" \
      org.opencontainers.image.description="Production FastAPI backend for Document Ingestion & RAG Chunking"

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    WEB_CONCURRENCY=2

# Create unprivileged runtime user & group
RUN groupadd --gid 10001 appuser && \
    useradd --uid 10001 --gid appuser --no-create-home --shell /usr/sbin/nologin appuser

WORKDIR /app

# Copy isolated virtualenv from builder
COPY --from=builder /opt/venv /opt/venv

# Copy application source & prepare writable upload directory
COPY --chown=appuser:appuser . /app
RUN mkdir -p /app/assets/files && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/', timeout=4)"]

# Gunicorn manages Uvicorn ASGI workers (worker count controlled via WEB_CONCURRENCY)
CMD ["gunicorn", "main:app", "--worker-class", "uvicorn.workers.UvicornWorker", "--bind", "0.0.0.0:8000", "--timeout", "120", "--graceful-timeout", "30", "--keep-alive", "5", "--access-logfile", "-", "--error-logfile", "-"]

