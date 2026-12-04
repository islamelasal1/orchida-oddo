# Orchida Odoo Connector — production image
FROM python:3.11-slim

# DejaVu fonts are required for Arabic-shaped PDF export.
RUN apt-get update \
    && apt-get install -y --no-install-recommends fonts-dejavu-core curl \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Install the package with both broker extras + the PostgreSQL driver.
COPY pyproject.toml README.md ./
COPY connector ./connector
RUN pip install --no-cache-dir ".[redis,rabbitmq]" psycopg2-binary

ENV ORCHIDA_DATA_DIR=/data \
    ORCHIDA_PDF_FONT_DIR=/usr/share/fonts/truetype/dejavu \
    PYTHONUNBUFFERED=1

# Keys + SQLite (if used) live here; mount a volume in production.
VOLUME /data
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD curl -fsS http://localhost:8000/healthz || exit 1

CMD ["python3", "-m", "uvicorn", "connector.app:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
