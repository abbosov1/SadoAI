FROM python:3.11-slim

# System dependencies for audio processing, TTS phonemizers, and git
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    libsndfile1 \
    espeak-ng \
    git \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Create non-root user (required by HuggingFace Spaces Docker runtime)
RUN useradd -m -u 1000 user
USER user

ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    HF_HOME=/home/user/app/models/hf_cache

WORKDIR $HOME/app

# Install Python dependencies first for better Docker layer caching
COPY --chown=user requirements.txt ./
RUN pip install --no-cache-dir --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Copy project source & reference voices
COPY --chown=user . .

# Ensure writable runtime directories exist
RUN mkdir -p data outputs models/hf_cache models/checkpoints

EXPOSE 7860

CMD ["python", "web_ui.py"]
