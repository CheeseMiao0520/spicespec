from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import IntegrityError
from .api import (
    products,
    specifications,
    change_requests,
    supplier_docs,
    audit,
    dashboard,
)  # noqa: F401
from .api.shared import router
from .models import Session
from .seed.generator import seed
from .services.activation import run


@asynccontextmanager
async def life(app):
    with Session.begin() as db:
        seed(db)
    with Session.begin() as db:
        run(db)
    yield


app = FastAPI(title="SpiceSpec", lifespan=life)


@app.exception_handler(IntegrityError)
async def conflict(request: Request, exc):
    return JSONResponse(
        {"detail": "Duplicate or conflicting record. Refresh and try again."},
        status_code=409,
    )


app.include_router(router)
app.include_router(router, prefix="/api", include_in_schema=False)
dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/", StaticFiles(directory=dist, html=True))
