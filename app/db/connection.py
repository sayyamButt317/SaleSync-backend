from functools import lru_cache
from fastapi import Depends
from supabase import Client, create_client
from app.config import config


@lru_cache
def get_supabase() -> Client:
    if not config.SUPABASE_URL or not config.SUPABASE_KEY:
        raise RuntimeError(
            "SUPABASE_URL and SUPABASE_KEY must be set. "
            "Use the service_role key on the backend (bypasses RLS)."
        )
    return create_client(config.SUPABASE_URL, config.SUPABASE_KEY)


def get_db() -> Client:
    """Alias for get_supabase — all DB access goes through Supabase."""
    return get_supabase()


def connect() -> Client:
    return get_supabase()


def close() -> None:
    get_supabase.cache_clear()


get_supabase_client = get_supabase
SupabaseDep = Depends(get_supabase)
