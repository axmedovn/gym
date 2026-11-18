# Single-image deployment for free hosts (Render / Koyeb / Fly).
#
# The Next.js app is exported to static files and served by FastAPI together
# with /api/v1, so the phone talks to one origin.  No Caddy, no second service,
# no persistent disk: the database is Neon Postgres and photos live in the
# member_photos table.

# ---------- 1. Build the frontend ----------
FROM node:20-alpine AS frontend
WORKDIR /build
ENV STATIC_EXPORT=1
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# ---------- 2. Runtime ----------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FRONTEND_DIR=/app/frontend

WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend /build/out ./frontend

# Render injects $PORT (usually 10000).  proxy-headers keeps request.url and
# the WebSocket scheme correct behind Render's HTTPS terminator.
EXPOSE 10000
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips=*"]
