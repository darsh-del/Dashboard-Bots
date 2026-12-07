import logging
import os
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import askbot, bucky_routes, dashboard, golden_tests, logs, users
from app.anthropic_client import get_client  # noqa: F401 (import kept here: tests override app.main.get_client)

logs.setup()
log = logging.getLogger("api")
app = FastAPI(title="Agent Console")
app.router.on_startup.append(users.ensure_superadmin)  # dashboard super admin from SUPERADMIN_* env


@app.middleware("http")
async def access_log(request: Request, call_next):
    """One line per request: id, method, path (never the query string), status, duration. /health is skipped."""
    rid, t0 = uuid.uuid4().hex[:8], time.time()
    try:
        resp = await call_next(request)
    except Exception as e:
        logs.event(log, "request_error", logging.ERROR, rid=rid, method=request.method, path=request.url.path,
                   error=type(e).__name__)
        raise
    if request.url.path != "/health":
        logs.event(log, "request", rid=rid, method=request.method, path=request.url.path, status=resp.status_code,
                   ms=int((time.time() - t0) * 1000))
    resp.headers["X-Request-Id"] = rid
    return resp


app.include_router(users.router)
app.include_router(dashboard.router)
app.include_router(bucky_routes.router)
app.include_router(golden_tests.router)
app.include_router(askbot.router)
# browser UI origin(s), comma-separated; empty = no CORS (same-origin SPA doesn't need this in prod)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o for o in os.environ.get("CORS_ORIGINS", "").split(",") if o],
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.get("/health")
def health():
    return {"ok": True}


# Dashboard SPA (built by `npm run build` in frontend/; Docker does it). Mounted LAST so API routes win. Absent in dev.
_dist = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
if os.path.isdir(_dist):
    from fastapi.staticfiles import StaticFiles
    app.mount("/", StaticFiles(directory=_dist, html=True), name="ui")
