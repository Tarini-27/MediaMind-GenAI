FROM python:3.13-slim
WORKDIR /app
# ffmpeg/ffprobe: video validation and thumbnails
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
# CPU-only torch (local speech-to-text and reranking for videos): about 5x smaller than the default CUDA build
RUN python3 -m pip install --no-cache-dir --extra-index-url https://download.pytorch.org/whl/cpu -r requirements.txt
COPY . .
ENV PYTHONPATH=/app/src:/app
EXPOSE 8000
CMD ["uvicorn", "mediamind.api.main:app", "--host", "0.0.0.0", "--port", "8000"]
