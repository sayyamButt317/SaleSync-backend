from contextlib import AsyncExitStack
from typing import Any

import redis.asyncio as aioredis
from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from app.agents.aesthetic.memory.stm import (
    STM_TTL_SECONDS,
    compile_aesthetic_with_stm,
)
from app.agents.realestate.graph.realestate_graph import realestate_graph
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
                ttl={
                    "default_ttl": STM_TTL_SECONDS,
                },
            )
        )

        await checkpointer.asetup()

        app.state.redis_exit_stack = stack
        app.state.redis_checkpointer = checkpointer

        # Aesthetic STM is owned by memory/stm.py
        app.state.aesthetic_agent = compile_aesthetic_with_stm(checkpointer)
        app.state.realestate_agent = realestate_graph.compile(
            checkpointer=checkpointer
        )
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
    app.state.redis_checkpointer = None
    app.state.aesthetic_agent = None
    app.state.realestate_agent = None


async def redis_info() -> dict[str, float | int]:
    redis_client = aioredis.from_url(config.REDIS_URL)
    try:
        info = await redis_client.info("memory")
        return {
            "used_memory_mb": (info["used_memory"] / (1024 * 1024)),
            "keys": await redis_client.dbsize(),
        }
    finally:
        await redis_client.aclose()
