FROM node:22-slim AS ui
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
COPY --from=ui /web/dist web/dist
RUN useradd -m campus && mkdir -p private && chown campus private
USER campus
CMD ["daphne","-b","0.0.0.0","-p","8765","campus.asgi:application"]
