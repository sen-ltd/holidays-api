# syntax=docker/dockerfile:1.6

# --- builder stage -----------------------------------------------------------
FROM python:3.12-alpine AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /build

COPY pyproject.toml README.md LICENSE ./
COPY src ./src

RUN pip install --no-cache-dir --prefix=/install "." \
    && pip install --no-cache-dir --prefix=/install "pytest>=8.0" "httpx>=0.27" \
    && find /install -name "__pycache__" -type d -exec rm -rf {} + \
    && find /install -name "tests" -type d -exec rm -rf {} +

# --- final stage -------------------------------------------------------------
FROM python:3.12-alpine AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH=/usr/local/bin:$PATH \
    PYTEST_ADDOPTS="--rootdir=/app /app/tests"

COPY --from=builder /install /usr/local

WORKDIR /app
COPY src ./src
COPY tests ./tests
COPY pyproject.toml README.md LICENSE ./

RUN adduser -D -s /bin/sh runner \
    && chown -R runner:runner /app
USER runner

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
    CMD python -c "import urllib.request,sys; \
    sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=2).status == 200 else 1)"

CMD ["python", "-m", "holidays_api"]
