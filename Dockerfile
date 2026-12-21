FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
# opencv-python (ditarik rapidocr) butuh libGL + libglib di slim.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /srv
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py db.py extract.py auth.py ./
COPY static ./static
COPY --from=web /web/dist ./web/dist
RUN useradd -r perspic && mkdir -p /data && chown perspic /data
USER perspic
ENV DB_PATH=/data/rekap.db UPLOAD_DIR=/data/uploads PORT=3007
EXPOSE 3007
# Satu worker: SQLite WAL satu penulis. OCR paralel diatur OCR_WORKERS.
CMD ["sh", "-c", "exec uvicorn app:app --host 0.0.0.0 --port ${PORT} --workers 1"]
