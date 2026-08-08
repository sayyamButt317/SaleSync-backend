import httpx
from app.config.credentials_config import config
from app.utils.printcolors import Colors


async def UploadMediaToMeta(
    file_bytes: bytes, mime_type: str, filename: str
) -> str | None:
    if not file_bytes:
        return None

    try:
        phone_number_id = "967002123161751"
        url = f"https://graph.facebook.com/v22.0/{phone_number_id}/media"
        headers = {
            "Authorization": f"Bearer {config.META_WHATSAPP_ACCESSSTOKEN}",
        }
        files = {"file": (filename, file_bytes, mime_type)}
        data = {
            "messaging_product": "whatsapp",
            "type": mime_type,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(url, headers=headers, data=data, files=files)

        response.raise_for_status()
        payload = response.json()
        media_id = payload.get("id")
        if not media_id:
            print(
                f"{Colors.RED}[upload_media_to_meta] No media id in response: {payload}"
            )
            return None
        return media_id
    except Exception as e:
        print(f"{Colors.RED}[upload_media_to_meta] Failed to upload media: {e}")
        return None
