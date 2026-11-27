# Stage 1: Build MSP React SPA
FROM node:20-alpine AS frontend-builder
WORKDIR /build/MSP/kisanseva_frontend
COPY MSP/kisanseva_frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY MSP/kisanseva_frontend/ ./
RUN npm run build

# Stage 2: Production Django + Gunicorn Runtime (Kubernetes Ready)
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8000

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends libpq-dev gcc curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/requirements.txt

COPY . /app
COPY --from=frontend-builder /build/MSP/kisanseva_frontend/dist /app/MSP/kisanseva_frontend/dist

# Ensure non-root user owns app directory
RUN useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /app/kisanseva/kisanseva/staticfiles \
    && chown -R appuser:appuser /app

USER appuser
WORKDIR /app/kisanseva/kisanseva

RUN SECRET_KEY=build-only-placeholder DEBUG=False python manage.py collectstatic --noinput || true

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl -fsS http://127.0.0.1:8000/healthz || exit 1

CMD ["gunicorn", "--config", "/app/gunicorn.conf.py", "kisanseva.wsgi:application"]
