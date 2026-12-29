from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from app.config import Settings
from app.db import make_engine


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    engine = make_engine(Settings())
    app.state.session_factory = sessionmaker(bind=engine)
    try:
        yield
    finally:
        engine.dispose()


app = FastAPI(title="Code To Couture Orders", version="0.1.0", lifespan=lifespan)


@app.get("/health", summary="Check process liveness")
def health() -> dict[str, Literal["ok"]]:
    return {"status": "ok"}
