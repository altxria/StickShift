FROM python:3.12-slim

WORKDIR /app

COPY requirements-server.txt ./
RUN pip install --no-cache-dir -r requirements-server.txt

COPY characters/ ./characters/
COPY controls/ ./controls/
COPY core/ ./core/
COPY gameplay/ ./gameplay/
COPY multiplayer/ ./multiplayer/
COPY rendering/ ./rendering/
COPY stages/ ./stages/

ENV PYTHONUNBUFFERED=1
ENV HOST=0.0.0.0
ENV PORT=8765

EXPOSE 8765

CMD ["python", "-m", "multiplayer.server"]
