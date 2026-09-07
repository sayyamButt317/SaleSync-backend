import httpx
from app.agents.aesthetic.state.aesthic_state import SenderType
from app.config.credentials_config import config
from app.core.exception import InternalServerErrorException
from app.db.connection import connect
from app.utils.helper.format import normalize_phone
from app.utils.printcolors import Colors


async def SendWhatsappTextMessage(to: str, text: str):
    print(f"{Colors.GREEN }[SendWhatsappTextMessage] To: {to}, Text: {text}")
    print("--------------------------------")
    headers = {
        "Authorization": f"Bearer {config.META_WHATSAPP_ACCESSSTOKEN}",
        "Content-Type": "application/json",
    }
    
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": text},
    }
    print(f"Payload: {payload}")
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.post(
                "https://graph.facebook.com/v22.0/912195958636325/messages",
                headers=headers,
                json=payload,
            )
            print(f"[send_whatsapp_text_message] Meta status_code: {response.status_code}")
            print(f"[send_whatsapp_text_message] Meta response: {response.json()}")
            if response.status_code != 200:
                print(f"[send_whatsapp_text_message] Meta error body: {response.text}")
                raise InternalServerErrorException(
                    message=f"Error: {response.status_code}, {response.text}"
                )
        except Exception as e:
            print(f"Error sending message: {e}")
            raise InternalServerErrorException(
                message=f"Error sending message: {str(e)}"
            ) from e


async def SendMessageFromClinicToUser(text: str, user_id: str, sender: SenderType):
    print(f"{Colors.GREEN}Entering into send_message_from_ishout_to_user")
    print("--------------------------------")

    try:
        supabase = connect()
        users_collection = (
            supabase.table("users").select("*").eq("id", user_id).execute()
        )
        rows = users_collection.data or []
        if not rows:
            raise InternalServerErrorException(message="User not found")

        user = rows[0]
        if not isinstance(user, dict):
            raise InternalServerErrorException(message="User not found")

        phone = user.get("phone")
        if not phone:
            raise InternalServerErrorException(message="User phone number not found")
        to = normalize_phone(str(phone))
        headers = {
            "Authorization": f"Bearer {config.META_WHATSAPP_ACCESSSTOKEN}",
            "Content-Type": "application/json",
        }

        payload = {
            "messaging_product": "whatsapp",
            "to": to,
            "type": "text",
            "text": {
                "body": text,
            },
        }

        print(f"{Colors.CYAN}Using PHONE_NUMBER_ID: {config.WHATSAPP_PHONE_NUMBER}")
        print(f"{Colors.CYAN}Payload: {payload}")
        print("--------------------------------")

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                "https://graph.facebook.com/v22.0/912195958636325/messages",
                headers=headers,
                json=payload,
            )

        print(f"{Colors.CYAN}Status: {response.status_code}")
        print(f"{Colors.CYAN}Response: {response.text}")
        print("--------------------------------")
        print(f"{Colors.YELLOW}Exiting from send_message_from_ishout_to_user")

        if response.status_code != 200:
            print(f"{Colors.RED}WhatsApp API error: {response.text}")
            print("--------------------------------")

    except Exception as e:
        print(f"{Colors.RED}Error sending message from ishout to user: {e}")
        print("--------------------------------")
        print(e)
        print("--------------------------------")
        return
