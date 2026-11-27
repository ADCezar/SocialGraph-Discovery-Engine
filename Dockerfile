FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    SG_HOST=0.0.0.0 \
    SG_PORT=8080 \
    SG_DB_PATH=/app/data/discovery.db \
    SG_CREDENTIALS_PATH=/app/data/credentials.local.json

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py .
COPY engine ./engine
COPY storage ./storage
COPY connectors ./connectors
COPY server ./server
COPY web ./web

RUN addgroup --system appgroup \
    && adduser --system --ingroup appgroup appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appgroup /app

USER appuser

EXPOSE 8080

CMD ["python", "app.py"]
