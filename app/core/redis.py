"""Redis lifecycle for LangGraph STM checkpointers.

Redis Cloud Essentials (30MB) has a low connection ceiling (~30).
We therefore:
- open ONE shared async client with a small pool (`max_connections`)
- pass that client into AsyncRedisSaver (so it does not open another pool)
- use TTL in **minutes** (LangGraph's unit), not seconds
"""

from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any

import redis.asyncio as aioredis
from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from app.agents.aesthetic.memory.stm import (
    STM_TTL_MINUTES,
    compile_aesthetic_with_stm,
)
from app.agents.realestate.graph.realestate_graph import realestate_graph
from app.config.credentials_config import config
from app.utils.printcolors import Colors

# Essentials plans alert around ~80% of ~30 connections.
# Keep the app pool small so local reload + deploy + webhooks don't exhaust it.
REDIS_MAX_CONNECTIONS = 8


async def initialize_redis(app: Any) -> None:
    if getattr(app.state, "aesthetic_agent", None) is not None:
        return

    stack = AsyncExitStack()
    await stack.__aenter__()

    try:
        redis_client = aioredis.from_url(
            config.REDIS_URL,
            max_connections=REDIS_MAX_CONNECTIONS,
            decode_responses=False,
            health_check_interval=30,
            socket_connect_timeout=5,
            socket_timeout=10,
            retry_on_timeout=True,
        )
        stack.push_async_callback(redis_client.aclose)

        # Pass the shared client so AsyncRedisSaver does NOT create a second pool.
        checkpointer = await stack.enter_async_context(
            AsyncRedisSaver.from_conn_string(
                redis_client=redis_client,
                ttl={
                    # LangGraph expects minutes (not seconds).
                    "default_ttl": STM_TTL_MINUTES,
                    "refresh_on_read": True,
                },
            )
        )
        # from_conn_string / __aenter__ already calls asetup() — do not call again.

        app.state.redis_exit_stack = stack
        app.state.redis_client = redis_client
        app.state.redis_checkpointer = checkpointer
        app.state.aesthetic_agent = compile_aesthetic_with_stm(checkpointer)
        app.state.realestate_agent = realestate_graph.compile(
            checkpointer=checkpointer
        )

        try:
            info = await redis_client.info("clients")
            connected = info.get("connected_clients")
            print(
                f"{Colors.GREEN}Redis initialized successfully "
                f"(pool_max={REDIS_MAX_CONNECTIONS}, "
                f"connected_clients={connected}){Colors.RESET}"
            )
        except Exception as probe_error:
            print(
                f"{Colors.GREEN}Redis initialized successfully "
                f"(pool_max={REDIS_MAX_CONNECTIONS}; "
                f"client probe failed: {probe_error}){Colors.RESET}"
            )
        print("--------------------------------")

    except Exception:
        await stack.aclose()
        raise


async def close_redis(app: Any) -> None:
    stack = getattr(app.state, "redis_exit_stack", None)

    if stack is not None:
        await stack.aclose()
    app.state.redis_exit_stack = None
    app.state.redis_client = None
    app.state.redis_checkpointer = None
    app.state.aesthetic_agent = None
    app.state.realestate_agent = None


async def redis_info(app: Any | None = None) -> dict[str, float | int | None]:
    """Memory + connection snapshot. Prefer the shared app client when available."""
    shared = None
    if app is not None:
        shared = getattr(getattr(app, "state", None), "redis_client", None)

    owns_client = shared is None
    redis_client = shared or aioredis.from_url(
        config.REDIS_URL,
        max_connections=1,
        socket_connect_timeout=5,
    )
    try:
        memory = await redis_client.info("memory")
        clients = await redis_client.info("clients")
        return {
            "used_memory_mb": round(memory["used_memory"] / (1024 * 1024), 3),
            "keys": await redis_client.dbsize(),
            "connected_clients": clients.get("connected_clients"),
            "pool_max_connections": REDIS_MAX_CONNECTIONS,
        }
    finally:
        if owns_client:
            await redis_client.aclose()
