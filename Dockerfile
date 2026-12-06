# Multi-stage image: build the Vue Mini App with Node, serve it with FastAPI.

FROM node:20-alpine AS frontend-build
# Устанавливаем кодировку для Node.js
ENV LANG C.UTF-8
ENV LC_ALL C.UTF-8
WORKDIR /frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build


FROM python:3.11-slim
# Устанавливаем кодировку для Python (чтобы русский текст не ломался)
ENV LANG C.UTF-8
ENV LC_ALL C.UTF-8
WORKDIR /app

COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/ ./
COPY --from=frontend-build /frontend/dist /app/static

ENV FRONTEND_DIR=/app/static
EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
