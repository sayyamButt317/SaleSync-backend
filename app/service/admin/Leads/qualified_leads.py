"""Read-side service for real-estate qualified leads."""

from app.config.credentials_config import config
from app.core.exception import InternalServerErrorException
from app.db.connection import get_supabase


async def get_qualified_leads(company_id: str | None = None) -> list[dict]:
    """Return qualified leads, newest first, optionally scoped to one company."""
    try:
        supabase = get_supabase()
        query = (
            supabase.table(config.SUPABASE_TABLE_QUALIFIED_LEADS)
            .select("*")
            .order("created_at", desc=True)
        )
        if company_id:
            query = query.eq("company_id", company_id)
        result = query.execute()
        return result.data or []
    except Exception as e:
        print("Error fetching qualified leads:", e)
        raise InternalServerErrorException(message="Error fetching qualified leads")
