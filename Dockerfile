# Stage 1: build the React frontend
FROM node:22-alpine AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# Stage 2: Python packages
FROM python:3.12-slim-bookworm AS packages
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PIP_DEFAULT_TIMEOUT=120 PIP_RETRIES=10 PIP_ROOT_USER_ACTION=ignore
RUN useradd --uid 1000 --create-home judge
WORKDIR /srv/backend
COPY backend/requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

# Stage 3: test tools and a browser. Kept before the code so that a code change does not download them again.
FROM packages AS test-packages
ENV PLAYWRIGHT_BROWSERS_PATH=/opt/browsers
COPY backend/requirements-dev.txt ./
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements-dev.txt
RUN playwright install --with-deps --only-shell chromium

# Stage 4: the image of the "tests" service
FROM test-packages AS tests
COPY backend/ ./
COPY prompts/ /srv/prompts/
COPY --from=frontend /build/dist /srv/frontend/
USER judge
CMD ["python", "-m", "pytest", "-p", "no:cacheprovider", "-ra", "-v", "tests"]

# Stage 5: the application, used by web, worker and migrate
FROM packages AS app
COPY backend/app/ ./app/
COPY backend/migrations/ ./migrations/
COPY backend/alembic.ini ./
COPY prompts/ /srv/prompts/
COPY --from=frontend /build/dist /srv/frontend/
USER judge
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-access-log"]
