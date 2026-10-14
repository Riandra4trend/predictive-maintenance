# Two stages: the web app is built with Node, then served by the API from a slim Python image.
# The product version arrives as a build argument, because the image has no root package.json.

FROM node:24-slim AS web
WORKDIR /app/web
COPY web/package.json web/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY package.json /app/package.json
COPY web/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
ARG APP_VERSION=0.1.0
ENV APP_VERSION=${APP_VERSION} \
    APP_ENV=production \
    ASSET_HEALTH_DATA_DIR=/data \
    WEB_DIST_DIR=/app/web/dist \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy
RUN pip install --no-cache-dir "uv>=0.12,<0.13"
WORKDIR /app
COPY pyproject.toml uv.lock .python-version ./
COPY simulator/ simulator/
COPY pipeline/ pipeline/
COPY api/ api/
RUN uv sync --frozen --no-dev
COPY docs/results/ docs/results/
COPY --from=web /app/web/dist web/dist
RUN useradd --create-home --uid 10001 appuser && mkdir -p /data && chown appuser /data
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health')"
CMD ["uv", "run", "--no-sync", "uvicorn", "health_api.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
