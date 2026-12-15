import logging
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.access import enforce_access
from app.config import get_settings
from app.logs import setup_logging
from app.routers import admin, auth, staff_problems, staff_tests, student
from app.services import health

setup_logging()
get_settings().check_production()
log = logging.getLogger("web")

# enforce_access runs for every route below and refuses anything it does not know.
app = FastAPI(title="Online Code Judge", docs_url=None, redoc_url=None, openapi_url=None,
              dependencies=[Depends(enforce_access)])

HEADERS = {
    # Monaco adds its own style elements, which is why inline styles are allowed. Inline scripts are not.
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; "
                               "font-src 'self' data:; worker-src 'self' blob:; object-src 'none'; "
                               "base-uri 'self'; form-action 'self'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
}


@app.middleware("http")
async def add_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.update(HEADERS)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
def invalid_request(_: Request, error: RequestValidationError) -> JSONResponse:
    """Say which field is wrong without repeating what was sent."""
    parts = [f"{'.'.join(str(p) for p in e['loc'] if p != 'body') or 'request'}: {e['msg']}" for e in error.errors()]
    return JSONResponse({"detail": "; ".join(parts)}, status_code=422)


@app.exception_handler(Exception)
def unexpected_error(request: Request, error: Exception) -> JSONResponse:
    log.error("unexpected error on %s %s", request.method, request.scope.get("path"),
              exc_info=(type(error), error, error.__traceback__))
    return JSONResponse({"detail": "Something went wrong on our side. Please try again."},
                        status_code=500, headers=HEADERS)


@app.get("/live")
def live() -> dict:
    """The web process itself is up. Used by the container health check."""
    return {"status": "ok"}


@app.get("/health")
def health_check() -> JSONResponse:
    report = health.check()
    return JSONResponse(report, status_code=200 if report["status"] == "ok" else 503)


for module in (auth, admin, staff_problems, staff_tests, student):
    app.include_router(module.router)

frontend = Path(get_settings().frontend_dir)
if (frontend / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=frontend / "assets"))


@app.get("/{path:path}")
def frontend_page(path: str):
    """Every other address belongs to the React router."""
    if path.startswith("api/"):
        return JSONResponse({"detail": "Not found"}, status_code=404)
    return FileResponse(frontend / "index.html")
