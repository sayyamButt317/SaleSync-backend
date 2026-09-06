from functools import lru_cache
from fastapi import Depends
from app.config import config
from app.db.postgres_client import PostgresClient, get_postgres_client


@lru_cache
def get_db() -> PostgresClient:
    if not config.DATABASE_URL:
        raise RuntimeError(
            "DATABASE_URL is not set. Example: "
            "postgresql://postgres:123@localhost:5432/SaleSync"
        )
    return get_postgres_client(config.DATABASE_URL)


def connect() -> PostgresClient:
    return get_db()


def close() -> None:
    get_db.cache_clear()


# Backward-compatible alias while the codebase migrates off Supabase naming.
get_supabase = get_db
get_supabase_client = get_db
SupabaseDep = Depends(get_db)
