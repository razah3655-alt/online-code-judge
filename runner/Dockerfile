FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    PIP_DEFAULT_TIMEOUT=120 PIP_RETRIES=10 PIP_ROOT_USER_ACTION=ignore
WORKDIR /srv
COPY runner/requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt
COPY runner/app ./app
# This process must talk to the Docker socket, which belongs to root. Compose drops every Linux capability,
# makes the filesystem read-only and publishes no port. See docs/decisions.md for the risk discussion.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "9000", "--no-access-log"]
