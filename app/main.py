from fastapi import FastAPI
from sqlalchemy import text

from app.api.add import router as add_router
from app.api.search import router as search_router
from app.core.logging import configure_logging
from app.db.session import engine

configure_logging()

app = FastAPI(title="MemCurator", version="0.1.0")
app.include_router(add_router, prefix="/v1", tags=["add"])
app.include_router(search_router, prefix="/v1", tags=["search"])


@app.get("/healthz")
async def healthz():
    return {"status": "ok", "service": "memcurator"}


@app.get("/readyz")
async def readyz():
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return {"status": "ready", "database": "ok"}
