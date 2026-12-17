FROM node:24-bookworm-slim AS frontend
WORKDIR /ui
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend ./
RUN npm run build

FROM postgres:16
RUN apt-get update && apt-get install -y --no-install-recommends python3-venv ca-certificates && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY LICENSE NOTICE /usr/share/doc/kasapg/
COPY requirements.txt .
RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r requirements.txt && install -d -o postgres -g postgres -m 700 /work /profile-keys
COPY kasapg ./kasapg
COPY --from=frontend /ui/dist/ ./kasapg/static/
USER postgres
ENV PYTHONDONTWRITEBYTECODE=1
ENTRYPOINT ["/opt/venv/bin/python", "-m", "uvicorn", "kasapg.app:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
