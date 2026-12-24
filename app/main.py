from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.routes import router
from app.db import close_db, init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    try:
        yield
    finally:
        await close_db()


app = FastAPI(title="Memory API", lifespan=lifespan)
app.include_router(router)
