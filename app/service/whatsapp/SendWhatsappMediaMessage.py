import httpx
from app.config.credentials_config import config
from app.core.exception import InternalServerErrorException
from app.utils.printcolors import Colors

async def SendWhatsappMediaMessage(
    to: str,
    media_type: str,
    media_url: str,
    caption: str | None = None,
    filename: str | None = None,
):
    headers = {
        "Authorization": f"Bearer {config.META_WHATSAPP_ACCESSSTOKEN}",
        "Content-Type": "application/json",
    }
    media_type_normalized = (media_type or "").strip().lower()
    if media_type_normalized not in {"image", "video", "audio", "document"}:
        raise InternalServerErrorException(
            message=f"Unsupported media type: {media_type_normalized}"
        )

    media_block = {"link": media_url}
    if media_type_normalized in {"image", "video"} and caption:
        media_block["caption"] = caption
    if media_type_normalized == "document" and filename:
        media_block["filename"] = filename
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": media_type_normalized,
        media_type_normalized: media_block,
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            response = await client.post(
                "https://graph.facebook.com/v22.0/967002123161751/messages",
                headers=headers,
                json=payload,
            )
            if response.status_code != 200:
                raise InternalServerErrorException(
                    message=f"Error: {response.status_code}, {response.text}"
                )
        except Exception as e:
            raise InternalServerErrorException(
                message=f"Error sending media message: {str(e)}"
            ) from e
