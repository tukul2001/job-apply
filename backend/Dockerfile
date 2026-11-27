# AI Career Agent — backend
# Local-first: SQLite + local file storage. No external services required.

FROM python:3.12-slim

WORKDIR /app

# Install dependencies first (better layer caching)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Non-root user
RUN useradd -m appuser && mkdir -p /data/uploads && chown -R appuser:appuser /data
USER appuser

# Application code
COPY app/ app/
COPY alembic/ alembic/
COPY alembic.ini .

# Production defaults: SQLite + uploads live in /data (mounted volume).
# DATABASE_URL uses 4 slashes = absolute path inside the container.
ENV DATABASE_URL=sqlite:////data/sql_app.db \
    UPLOAD_DIR=/data/uploads \
    PYTHONUNBUFFERED=1

EXPOSE 8000

# python:3.12-slim has no curl — use python's urllib for the healthcheck
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=5 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/v1/health').status == 200 else 1)"

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
