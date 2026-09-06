from app.db.connection import get_supabase


async def get_whatsapp_connection_by_phone_number_id(
    phone_number_id: str,
):

    supabase = get_supabase()

    result = (
        supabase
        .table("whatsapp_connections")
        .select(
            """
            id,
            company_id,
            phone_number_id,
            business_account_id,
            phone_number,
            display_name,
            access_token
            """
        )
        .eq("phone_number_id", phone_number_id)
        .eq("is_active", True)
        .limit(1)
        .execute()
    )

    if not result.data:
        return None

    return result.data[0]
    