from contextlib import AsyncExitStack
from typing import Any

from langgraph.checkpoint.redis.aio import AsyncRedisSaver
import redis.asyncio as aioredis

from app.agents.aesthetic.graph.aesthetic_graph import aesthetic_graph
from app.config.credentials_config import config
from app.utils.printcolors import Colors


async def initialize_redis(app: Any) -> None:
    if getattr(app.state, "aesthetic_agent", None) is not None:
        return

    stack = AsyncExitStack()
    await stack.__aenter__()
    try:
        checkpointer = await stack.enter_async_context(
            AsyncRedisSaver.from_conn_string(
                config.REDIS_URL,
                ttl={"default_ttl": 86400},  # 1 day
            )
        )
        await checkpointer.asetup()
        app.state.redis_exit_stack = stack
        app.state.aesthetic_agent = aesthetic_graph.compile(checkpointer=checkpointer)
        print(f"{Colors.GREEN}Redis initialized successfully")
        print("--------------------------------")
    except Exception:
        await stack.aclose()
        raise


async def close_redis(app: Any) -> None:
    stack = getattr(app.state, "redis_exit_stack", None)
    if stack is not None:
        await stack.aclose()
        app.state.redis_exit_stack = None


async def redis_info() -> dict[str, float | int]:
    r = aioredis.from_url(config.REDIS_URL)
    try:
        info = await r.info("memory")
        return {
            "used_memory_mb": info["used_memory"] / (1024 * 1024),
            "keys": await r.dbsize(),
        }
    finally:
        await r.aclose()
