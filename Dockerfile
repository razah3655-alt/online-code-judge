# Stage 1: build the React frontend
FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: the Python application, used by web, worker and migrate
FROM python:3.12-slim AS app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --uid 1000 --create-home judge
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY prompts/ /srv/prompts/
COPY --from=frontend /build/dist /srv/frontend/
USER judge
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]

# Stage 3: the same application plus test tools and a browser
FROM app AS tests
USER root
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
RUN pip install --no-cache-dir -r requirements-dev.txt && playwright install --with-deps chromium-headless-shell
USER judge
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider", "-ra", "-v", "tests"]
