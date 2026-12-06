# syntax=docker/dockerfile:1
FROM python:3.12-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    SECUREMSG_HOST=0.0.0.0 \
    SECUREMSG_PORT=8000 \
    SECUREMSG_DB=/data/server.db

WORKDIR /app

COPY pyproject.toml README.md LICENSE ./
COPY securemsg ./securemsg

# Solo dependencias del servidor: la imagen no incluye Qt/PySide6.
RUN pip install --no-cache-dir \
        "fastapi>=0.115" \
        "uvicorn[standard]>=0.30" \
        "websockets>=13" \
        "httpx>=0.27" \
        "cryptography>=43" \
    && pip install --no-cache-dir --no-deps . \
    && useradd --system --uid 10001 --home /app securemsg \
    && mkdir -p /data \
    && chown -R securemsg:securemsg /app /data

USER securemsg
VOLUME ["/data"]
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=3)"

CMD ["securemsg-server"]
