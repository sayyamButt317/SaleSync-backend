from app.core.exception import InternalServerErrorException
from app.schema.realestate.property_schema import PropertyCreate
from app.config.credentials_config import config
from app.db.connection import get_supabase
from app.utils.embeddings import embed_text, property_to_text


async def add_property(data: PropertyCreate) -> dict:
    try:
        row = data.model_dump()
        row["company_id"] = str(row["company_id"])  # UUID → string for Supabase

        text = property_to_text(row)
        row["embedding"] = await embed_text(text)

        supabase = get_supabase()
        result = (
            supabase.table(config.SUPABASE_TABLE_PROPERTIES)
            .insert(row)
            .execute()
        )
        inserted = result.data[0] if result.data else {}
        inserted.pop("embedding", None)
        return inserted
    except Exception as e:
        print("Error:", e)
        raise InternalServerErrorException(message="Error storing property")


async def get_properties(company_id: str | None = None) -> list[dict]:
    try:
        supabase = get_supabase()
        query = supabase.table(config.SUPABASE_TABLE_PROPERTIES).select(
            "property_id, company_id, property_type, bedrooms, area, location, price, status, description, images, created_at"
        )
        if company_id:
            query = query.eq("company_id", company_id)
        result = query.order("created_at", desc=True).execute()
        return result.data or []
    except Exception as e:
        print("Error:", e)
        raise InternalServerErrorException(message="Error fetching properties")
