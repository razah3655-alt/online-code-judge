from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.logs import setup_logging
from app.services import health

setup_logging()
get_settings().check_production()

app = FastAPI(title="Online Code Judge", docs_url=None, redoc_url=None, openapi_url=None)


@app.get("/live")
def live() -> dict:
    """The web process itself is up. Used by the container health check."""
    return {"status": "ok"}


@app.get("/health")
def health_check() -> JSONResponse:
    report = health.check()
    return JSONResponse(report, status_code=200 if report["status"] == "ok" else 503)


frontend = Path(get_settings().frontend_dir)
if (frontend / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=frontend / "assets"))


@app.get("/{path:path}", include_in_schema=False)
def frontend_page(path: str):
    """Every other address belongs to the React router."""
    if path.startswith("api/"):
        return JSONResponse({"detail": "Not found"}, status_code=404)
    return FileResponse(frontend / "index.html")
