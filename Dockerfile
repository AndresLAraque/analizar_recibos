FROM python:3.11-slim

# Metadata
LABEL maintainer="Andres <noreply@example.com>"

# Prevent python from writing pyc files to disc and buffering stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install system deps (if any) and python deps
# Use the canonical requirements.txt (single source of truth)
COPY requirements.txt ./requirements.txt
RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential \
    && pip install --upgrade pip \
    && pip install --no-cache-dir -r requirements.txt \
    && apt-get purge -y --auto-remove build-essential \
    && rm -rf /var/lib/apt/lists/*

# Copy application code
COPY . .

# Default command: run the extraction script which generates extraction.json
CMD ["python", "extract_from_annotations.py"]
