FROM python:3.12-slim
WORKDIR /app

COPY pyproject.toml .
COPY app/ app/
RUN pip install --no-cache-dir .

COPY resources/extract_facts.jinja resources/extract_facts.jinja
COPY alembic.ini .
COPY migrations/ migrations/

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
