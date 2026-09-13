
from __future__ import annotations
from contextlib import AsyncExitStack
from typing import Any
import redis.asyncio as aioredis
from langgraph.checkpoint.redis.aio import AsyncRedisSaver

from app.agents.aesthetic.graph.aesthetic_graph import WhatsappAestheticGraph_app
from app.agents.aesthetic.memory.stm import STM_TTL_MINUTES
from app.agents.realestate.graph.realestate_graph import realestate_graph
from app.config.credentials_config import config
from app.utils.printcolors import Colors

# Essentials often allows only ~30 connections total across ALL clients.
REDIS_MAX_CONNECTIONS = 2


def _redis_checkpoint_enabled() -> bool:
    return str(getattr(config, "ENABLE_REDIS_CHECKPOINT", "false")).lower() in {
        "1",
        "true",
        "yes",
        "on",
    }


async def _kill_idle_clients(redis_client: Any, *, max_idle_seconds: int = 60) -> int:
    """Drop idle Redis connections left by reloads / frozen serverless."""
    killed = 0
    try:
        clients = await redis_client.client_list()
        for client in clients or []:
            try:
                idle = int(client.get("idle") or 0)
                name = str(client.get("name") or "")
                flags = str(client.get("flags") or "")
                if "myself" in flags.lower() or name == "salesync-api":
                    continue
                if idle >= max_idle_seconds:
                    addr = client.get("addr")
                    if addr:
                        await redis_client.client_kill(addr)
                        killed += 1
            except Exception:
                continue
    except Exception as exc:
        print(f"[redis] idle client cleanup skipped: {exc}")
    return killed


async def initialize_redis(app: Any) -> None:
    # Always wire aesthetic without Redis (Supabase STM).
    app.state.aesthetic_agent = WhatsappAestheticGraph_app

    if getattr(app.state, "realestate_agent", None) is not None and getattr(
        app.state, "redis_initialized", False
    ):
        return

    if not _redis_checkpoint_enabled():
        app.state.redis_exit_stack = None
        app.state.redis_client = None
        app.state.redis_checkpointer = None
        # In-process memory only — fine for single-instance realestate demos.
        app.state.realestate_agent = realestate_graph.compile()
        app.state.redis_initialized = True
        print(
            f"{Colors.GREEN}Aesthetic STM: Supabase | Redis checkpoint: OFF "
            f"(set ENABLE_REDIS_CHECKPOINT=true to enable){Colors.RESET}"
        )
        print("--------------------------------")
        return

    stack = AsyncExitStack()
    await stack.__aenter__()

    try:
        redis_client = aioredis.from_url(
            config.REDIS_URL,
            max_connections=REDIS_MAX_CONNECTIONS,
            single_connection_client=True,
            decode_responses=False,
            socket_connect_timeout=5,
            socket_timeout=10,
            socket_keepalive=True,
            health_check_interval=30,
            retry_on_timeout=True,
        )
        try:
            await redis_client.client_setname("salesync-api")
        except Exception:
            pass
        stack.push_async_callback(redis_client.aclose)

        killed = await _kill_idle_clients(redis_client)
        checkpointer = await stack.enter_async_context(
            AsyncRedisSaver.from_conn_string(
                redis_client=redis_client,
                ttl={
                    "default_ttl": STM_TTL_MINUTES,
                    "refresh_on_read": True,
                },
            )
        )

        app.state.redis_exit_stack = stack
        app.state.redis_client = redis_client
        app.state.redis_checkpointer = checkpointer
        app.state.realestate_agent = realestate_graph.compile(
            checkpointer=checkpointer
        )
        app.state.redis_initialized = True

        try:
            info = await redis_client.info("clients")
            connected = info.get("connected_clients")
            print(
                f"{Colors.GREEN}Redis ON for realestate "
                f"(single_conn, killed_idle={killed}, "
                f"connected_clients={connected}){Colors.RESET}"
            )
        except Exception as probe_error:
            print(
                f"{Colors.GREEN}Redis ON for realestate "
                f"(probe failed: {probe_error}){Colors.RESET}"
            )
        print("--------------------------------")

    except Exception as exc:
        await stack.aclose()
        app.state.redis_exit_stack = None
        app.state.redis_client = None
        app.state.redis_checkpointer = None
        app.state.realestate_agent = realestate_graph.compile()
        app.state.redis_initialized = True
        print(
            f"{Colors.YELLOW}Redis init failed ({exc}); "
            f"realestate using memory saver{Colors.RESET}"
        )
        print("--------------------------------")
        # Do not raise — aesthetic does not need Redis.


async def close_redis(app: Any) -> None:
    stack = getattr(app.state, "redis_exit_stack", None)
    if stack is not None:
        await stack.aclose()
    app.state.redis_exit_stack = None
    app.state.redis_client = None
    app.state.redis_checkpointer = None
    app.state.aesthetic_agent = None
    app.state.realestate_agent = None
    app.state.redis_initialized = False


async def redis_info(app: Any | None = None) -> dict[str, float | int | None | str]:
    shared = None
    if app is not None:
        shared = getattr(getattr(app, "state", None), "redis_client", None)

    if shared is None:
        return {
            "redis_checkpoint": "off",
            "aesthetic_stm": "supabase",
            "connected_clients": None,
            "pool_max_connections": 0,
        }

    memory = await shared.info("memory")
    clients = await shared.info("clients")
    return {
        "redis_checkpoint": "on",
        "aesthetic_stm": "supabase",
        "used_memory_mb": round(memory["used_memory"] / (1024 * 1024), 3),
        "keys": await shared.dbsize(),
        "connected_clients": clients.get("connected_clients"),
        "pool_max_connections": REDIS_MAX_CONNECTIONS,
    }
