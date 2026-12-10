# Y NOT AI TRADING (Tulipa) – one image: FastAPI backend + built React dashboard.

# ---- 1) build the dashboard ------------------------------------------------
# Node LTS line (D33). Dependabot ignores major jumps of node, see .github/dependabot.yml.
FROM node:26-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# ---- 2) runtime -------------------------------------------------------------
FROM python:3.13-slim AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    TULIPA_DATA_DIR=/data \
    TULIPA_CONTAINER=1 \
    TULIPA_FRONTEND_DIR=/app/frontend
# Unprivileged user – the container never runs as root.
RUN groupadd --gid 10001 tulipa \
 && useradd --uid 10001 --gid tulipa --no-create-home --shell /usr/sbin/nologin tulipa
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY VERSION /app/VERSION
RUN rm -rf tests && mkdir -p /data && chown tulipa:tulipa /data
COPY --from=frontend /build/dist /app/frontend
USER tulipa
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/health', timeout=4)" || exit 1
CMD ["python", "-c", "from api.main import run; run()"]
