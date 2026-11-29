FROM python:3.12-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0 shared-mime-info fonts-noto-core \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --shell /bin/sh --uid 10001 smtii

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/backend

WORKDIR /app
COPY backend/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY backend /app/backend
COPY alembic.ini /app/alembic.ini

RUN mkdir -p /var/lib/cdp/evidence /var/lib/cdp/checkpoints /var/lib/cdp/backups \
    && chown -R smtii:smtii /var/lib/cdp /app \
    && chmod 700 /var/lib/cdp/evidence /var/lib/cdp/checkpoints /var/lib/cdp/backups

USER smtii
EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=3)"

CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
