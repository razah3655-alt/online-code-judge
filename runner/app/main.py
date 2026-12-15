import docker
from fastapi import FastAPI

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
client = docker.from_env(timeout=30)


@app.get("/health")
def health() -> dict:
    client.ping()
    return {"status": "ok"}
