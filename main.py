import utils.net
import utils.clients
import utils.http_session
import utils.transport
import utils.session
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from starlette.middleware.sessions import SessionMiddleware
import uvicorn
from fastapi.middleware.cors import CORSMiddleware
from app.api.api import api_router
from app.config.credentials_config import config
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
    # Aesthetic agent never depends on Redis (Supabase STM).
    from app.agents.aesthetic.graph.aesthetic_graph import WhatsappAestheticGraph_app

    app.state.aesthetic_agent = WhatsappAestheticGraph_app
    try:
        await initialize_redis(app)
    except Exception as exc:
        logging.exception("Redis init failed; aesthetic still available: %s", exc)
        app.state.aesthetic_agent = WhatsappAestheticGraph_app
        app.state.realestate_agent = getattr(app.state, "realestate_agent", None)
        app.state.redis_exit_stack = None
        app.state.redis_checkpointer = None
        app.state.redis_client = None
    yield
    try:
        await close_redis(app)
    except Exception as exc:
        logging.exception("Redis shutdown failed: %s", exc)
    close()


app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["*"],
)
app.add_middleware(SessionMiddleware, secret_key=config.SECRET_KEY)
app.include_router(api_router)

if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
    )
