FROM node:22-alpine AS frontend

WORKDIR /app/frontend
COPY frontend/ ./
RUN npm ci && npm run build

FROM python:3.12-slim AS runtime

WORKDIR /app/backend

ENV HF_HOME=/home/app/.cache/huggingface \
    VECTOR_BACKEND=faiss \
    RECOMMENDER_BACKEND=hybrid \
    PINECONE_API_KEY="" \
    FRONTEND_DIST_PATH=/app/frontend/dist \
    PYTHONUNBUFFERED=1

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch \
    && pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend /app/frontend/dist /app/frontend/dist

RUN useradd --create-home --uid 10001 --user-group app \
    && mkdir -p "$HF_HOME" /app/backend/.cache/embeddings \
    && chown -R app:app /app/backend /app/frontend /home/app

USER app

RUN python scripts/download_model.py \
    && HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 python scripts/warm_cache.py

ENV HF_HUB_OFFLINE=1 \
    TRANSFORMERS_OFFLINE=1

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; response = urlopen('http://127.0.0.1:8000/api/health', timeout=3); raise SystemExit(0 if response.status == 200 else 1)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
