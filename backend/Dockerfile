# Voxara Backend — FastAPI + ReportLab (with Tamil Unicode fonts)
# Build context: repository root (.) so backend/ and data/product_pdfs/ are both included.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# Install curl (healthcheck) and Tamil/Unicode fonts required by ReportLab PDF rendering
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    fonts-noto-core \
    fonts-lohit-taml \
    fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies first for optimal Docker layer caching
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/backend/requirements.txt

# Copy backend source and official product PDFs required by Product Intelligence
COPY backend /app/backend
COPY data/product_pdfs /app/data/product_pdfs

# Ensure local SQLite data and file storage directories exist (mounted as persistent volumes in Compose)
RUN mkdir -p /app/backend/data /app/backend/storage/audio /app/backend/storage/reports

EXPOSE 8000

HEALTHCHECK --interval=15s --timeout=5s --start-period=15s --retries=5 \
    CMD curl -fsS http://localhost:8000/api/health || exit 1

CMD ["uvicorn", "app.main:app", "--app-dir", "backend", "--host", "0.0.0.0", "--port", "8000"]
