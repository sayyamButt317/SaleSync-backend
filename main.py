import utils.net
import utils.clients
import utils.http_session
import utils.transport
import utils.session
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
import uvicorn

from app.api.api import api_router
from app.core.redis import close_redis, initialize_redis
from app.db.connection import close, connect

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    connect()
    await initialize_redis(app)
    yield
    await close_redis(app)
    close()


app = FastAPI(lifespan=lifespan)
app.include_router(api_router)

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
