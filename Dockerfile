# Development image. A hardened production image is Day 18 work.
FROM python:3.14-slim AS runtime
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY pyproject.toml README.md alembic.ini ./
COPY app ./app
COPY migrations ./migrations
RUN pip install --no-cache-dir -e . && useradd --create-home appuser
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS test
USER root
RUN pip install --no-cache-dir -e ".[dev]"
COPY tests ./tests
USER appuser
CMD ["pytest", "-m", "integration", "-p", "no:cacheprovider", "-v"]
