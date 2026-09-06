

class WhatsAppConnection(TypedDict):
    phone_number_id: str
    business_account_id: str | None
    access_token: str
    phone_number: str | None
    display_name: str | None