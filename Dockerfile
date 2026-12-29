# Development image. A hardened production image is Day 18 work.
FROM python:3.14-slim AS runtime
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

# Heavy, rarely changing layers first, so code edits rebuild quickly.
# CPU-only PyTorch: the default Linux build also downloads large GPU libraries.
RUN pip install --no-cache-dir torch==2.16.0 torchvision==0.29.2 \
    --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir "docling-slim[format-pdf,models-local,convert-core]==2.159.2" \
    opencv-python-headless==5.1.0.95
# Fail the build now, not at the first upload, if a model library is missing.
RUN python -c "import rtree, scipy, docling_ibm_models.tableformer.data_management.tf_predictor"
# Fetch the layout and table models now, so parsing needs no internet.
RUN python -c "from pathlib import Path; \
    from docling.utils.model_downloader import download_models; \
    download_models(Path('/opt/models'), with_layout=True, with_tableformer=True, \
    with_form_field_classifier=False, with_code_formula=False, \
    with_picture_classifier=False, with_rapidocr=False)"
ENV UPLOAD_ARTIFACTS_PATH=/opt/models UPLOAD_DIRECTORY=/data/uploads HF_HUB_OFFLINE=1

COPY pyproject.toml README.md alembic.ini ./
COPY app ./app
COPY migrations ./migrations
RUN pip install --no-cache-dir -e ".[parser]" && useradd --create-home appuser \
    && mkdir -p /data/uploads && chown appuser /data/uploads
USER appuser
EXPOSE 8000
CMD ["uvicorn", "app.api.main:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]

FROM runtime AS test
USER root
RUN pip install --no-cache-dir -e ".[dev,parser]"
COPY tests ./tests
USER appuser
CMD ["pytest", "-m", "integration", "-p", "no:cacheprovider", "-v"]
