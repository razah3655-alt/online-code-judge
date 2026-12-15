FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /srv
COPY runner/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY runner/app ./app
# This process must talk to the Docker socket, which belongs to root. Compose drops every Linux capability,
# makes the filesystem read-only and publishes no port. See docs/decisions.md for the risk discussion.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "9000", "--no-access-log"]
