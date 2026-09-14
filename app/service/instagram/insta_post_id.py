import json
import httpx
from app.config.credentials_config import config

url = (
    f"https://graph.facebook.com/v23.0/{config.IG_BUSINESS_ID}/media"
    f"?fields=id,caption,media_type,permalink,timestamp"
    f"&access_token={config.INSTAPAGE_ACCESS_TOKEN}"
)

with httpx.Client(timeout=20.0) as client:
    response = client.get(url)
    response.raise_for_status()
    data = response.json()

print(json.dumps(data, indent=4))
