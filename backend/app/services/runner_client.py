"""HTTP client for the runner service. Only the worker uses it."""
import httpx

from app.config import get_settings

settings = get_settings()
http = httpx.Client(
    base_url=settings.runner_url,
    headers={"X-Runner-Token": settings.runner_token},
    timeout=httpx.Timeout(120, connect=5),
    limits=httpx.Limits(max_connections=50),
    trust_env=False,
)


def health() -> dict:
    try:
        return http.get("/health", timeout=5).json()
    except (httpx.HTTPError, ValueError):
        return {"status": "down"}
