FROM python:3.11-slim

# ffmpeg est nécessaire pour pydub/mixing.py dès que vous l'activez
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./backend/
COPY frontend/ ./frontend/

RUN mkdir -p storage/audio storage/plans

WORKDIR /app/backend

EXPOSE 8000

# Railway (et la plupart des PaaS) injectent une variable PORT dynamique.
# On l'utilise si présente, sinon on retombe sur 8000 en local.
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000}"]
