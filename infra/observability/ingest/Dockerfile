FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN pip install --no-cache-dir "psycopg[binary]>=3.2,<4"

COPY scripts/sync_aiven_to_elasticsearch.py /app/

CMD ["python", "/app/sync_aiven_to_elasticsearch.py"]
