FROM python:3.14-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

RUN useradd --create-home --uid 10001 appuser

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY main.py models.py alembic.ini ./
COPY migrations ./migrations

USER appuser
EXPOSE 8000

# Apply any pending migrations, then start the API
CMD ["sh", "-c", "python -m alembic upgrade head && exec fastapi run main.py --host 0.0.0.0 --port 8000"]