# Kul web app: static React app + FastAPI server that runs Kul with Patram 1.5 on a GPU elsewhere (Modal).
FROM node:20-slim AS web
WORKDIR /web
COPY web/package.json ./
RUN npm install --no-audit --no-fund
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends tesseract-ocr && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY server/requirements.txt server/requirements.txt
RUN pip install --no-cache-dir -r server/requirements.txt
COPY kul/ kul/
COPY server/ server/
COPY --from=web /web/dist web/dist
ENV KUL_CACHE=/tmp/kul_cache PYTHONUNBUFFERED=1
EXPOSE 8080
CMD ["uvicorn", "server.app:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
