FROM python:3.11-slim-bookworm

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    BLENDER_BIN=/usr/bin/blender \
    ARTIFACT_DIR=/tmp/blender-artifacts

RUN apt-get update && apt-get install -y --no-install-recommends \
    blender \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY app.py blender_job.py ./
RUN mkdir -p /tmp/blender-artifacts

EXPOSE 8000
CMD ["sh", "-c", "uvicorn app:app --host 0.0.0.0 --port ${PORT}"]
