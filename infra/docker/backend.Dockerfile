# syntax=docker/dockerfile:1.7
# Backend API + trading engine. Build context: apps/backend
# Runs as a non-root user, single process (ONE engine per account — never scale this with workers/replicas).

FROM python:3.13-slim AS deps
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
WORKDIR /build
COPY pyproject.toml .
# Install only the runtime dependencies (+ ccxt for Binance/Bybit); dev tools stay out of the image.
RUN python - <<'PY' > requirements.txt
import tomllib
p = tomllib.load(open("pyproject.toml", "rb"))["project"]
print("\n".join(p["dependencies"] + p["optional-dependencies"]["brokers"]))
PY
RUN python -m venv /venv && /venv/bin/pip install -r requirements.txt

FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PATH=/venv/bin:$PATH \
    APP_ENV=production DATA_DIR=/data
RUN groupadd --system --gid 10001 robot \
 && useradd --system --uid 10001 --gid robot --home-dir /nonexistent --shell /usr/sbin/nologin robot \
 && mkdir -p /data && chown robot:robot /data
COPY --from=deps /venv /venv
# The app expects to live at <repo>/apps/backend (it resolves the repo root from its own path).
WORKDIR /srv/apps/backend
COPY --chown=root:root app ./app
USER robot
EXPOSE 8000
VOLUME ["/data"]
HEALTHCHECK --interval=20s --timeout=5s --start-period=40s --retries=3 \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8000/live', timeout=4).status == 200 else 1)"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--no-server-header"]
