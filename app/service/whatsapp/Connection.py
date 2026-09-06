from typing import TypedDict

from app.db.connection import get_supabase


class WhatsAppConnection(TypedDict):
    phone_number_id: str
    business_account_id: str | None
    access_token: str
    phone_number: str | None
    display_name: str | None


async def get_whatsapp_connection(
    company_id: str,
) -> WhatsAppConnection | None:

    supabase = get_supabase()

    result = (
        supabase
        .table("whatsapp_connections")
        .select(
            """
            phone_number_id,
            business_account_id,
            access_token,
            phone_number,
            display_name
            """
        )
        .eq("company_id", company_id)
        .eq("is_active", True)
        .limit(1)
        .execute()
    )

    if not result.data:
        return None

    row = result.data[0]

    return {
        "phone_number_id": row["phone_number_id"],
        "business_account_id": row.get("business_account_id"),
        "access_token": row["access_token"],
        "phone_number": row.get("phone_number"),
        "display_name": row.get("display_name"),
    }