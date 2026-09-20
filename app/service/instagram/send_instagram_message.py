import httpx
from app.config import config
from app.core.exception import InternalServerErrorException


async def SendInstagramMessage(message: str, recipient_id: str):
    if not message:
        raise InternalServerErrorException(message="Message is required")
    try:
        token = config.PAGE_ACCESS_TOKEN
        version = getattr(config, "IG_GRAPH_API_VERSION", None) or getattr(
            config, "WHATSAPP_GRAPH_API_VERSION", "v22.0"
        )
        backend_url = f"https://graph.facebook.com/{version}/me/messages"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        payload = {"recipient": {"id": recipient_id}, "message": {"text": message}}

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(backend_url, json=payload, headers=headers)
            print(
                f"[Send_Insta_Message] status={response.status_code} to={recipient_id}"
            )
            if response.status_code >= 400:
                raise InternalServerErrorException(
                    message=f"Instagram send failed: {response.text}"
                )
    except InternalServerErrorException:
        raise
    except Exception as e:
        raise InternalServerErrorException(message=str(e)) from e
