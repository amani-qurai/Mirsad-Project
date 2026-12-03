# Mirsad API — FastAPI on Python 3.12 (ADR-0001).
FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /srv
COPY pyproject.toml ./
COPY app ./app
COPY alembic.ini ./
COPY migrations ./migrations
RUN pip install . && useradd --system --no-create-home mirsad
USER mirsad
EXPOSE 8000
# The schema is brought up to date before the API starts, so `docker compose up` on a
# clean machine gives a ready database (AC-1). Migrations only ever add (NN-7, D-025).
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.api.main:app --host 0.0.0.0 --port 8000"]
