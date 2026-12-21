FROM node:24-bookworm-slim AS web
WORKDIR /work
COPY frontend/package*.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ .
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /work/backend
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt && useradd -m operator
COPY backend/ .
COPY --from=web /work/dist /work/frontend/dist
USER operator
CMD ["sh","-c","alembic upgrade head && exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000"]
