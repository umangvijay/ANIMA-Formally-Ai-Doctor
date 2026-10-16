# ---- Auscula API ----
FROM python:3.11-slim

WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app ./app
COPY seed ./seed
COPY alembic.ini .
COPY migrations ./migrations

# data dir is mounted as a volume in compose
ENV DATA_DIR=/data/vitalens
VOLUME ["/data/vitalens"]

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
