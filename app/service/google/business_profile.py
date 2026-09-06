from datetime import datetime, timedelta, timezone
from typing import Any, cast
import httpx
from authlib.integrations.starlette_client import OAuth
from authlib.integrations.starlette_client.apps import StarletteOAuth2App
from fastapi import HTTPException
from app.agents.googlereview.schema.review_schema import (
    GoogleBusinessAccount,
    GoogleBusinessLocation,
    GoogleConnectStatusResponse,
)
from app.config.credentials_config import config
from app.db.connection import get_supabase

GOOGLE_BUSINESS_SCOPES = [
    "openid",
    "email",
    "profile",
    "https://www.googleapis.com/auth/business.manage",
]

oauth = OAuth()
oauth.register(
    name="google",
    client_id=config.GOOGLE_CLIENT_ID,
    client_secret=config.GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={"scope": " ".join(GOOGLE_BUSINESS_SCOPES)},
)


def get_google_oauth_client() -> StarletteOAuth2App:
    if not config.GOOGLE_CLIENT_ID or not config.GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=500,
            detail=(
                "Google OAuth is not configured. "
                "Set GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET."
            ),
        )

    client = oauth.create_client("google")
    if client is None:
        raise HTTPException(
            status_code=500,
            detail="Google OAuth client is not registered.",
        )
    return client


def _first_row(result_data: list[Any] | None) -> dict[str, Any] | None:
    if not result_data:
        return None
    row = result_data[0]
    return cast(dict[str, Any], row) if isinstance(row, dict) else None


async def fetch_google_accounts(access_token: str) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            "https://mybusinessaccountmanagement.googleapis.com/v1/accounts",
            headers={"Authorization": f"Bearer {access_token}"},
        )
    if response.status_code != 200:
        raise HTTPException(
            status_code=response.status_code,
            detail=f"Failed to fetch Google Business accounts: {response.text}",
        )
    return response.json().get("accounts", [])


async def fetch_google_locations(
    access_token: str, account_name: str
) -> list[dict[str, Any]]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            f"https://mybusinessbusinessinformation.googleapis.com/v1/{account_name}/locations",
            headers={"Authorization": f"Bearer {access_token}"},
            params={"readMask": "name,title,storeCode,storefrontAddress"},
        )
    if response.status_code != 200:
        print(
            f"[GoogleBusiness] locations fetch failed for {account_name}: "
            f"{response.text}"
        )
        return []
    return response.json().get("locations", [])


def map_accounts(raw_accounts: list[dict[str, Any]]) -> list[GoogleBusinessAccount]:
    return [
        GoogleBusinessAccount(
            name=item.get("name", ""),
            account_name=item.get("accountName"),
            type=item.get("type"),
            role=item.get("role"),
        )
        for item in raw_accounts
    ]


def map_locations(raw_locations: list[dict[str, Any]]) -> list[GoogleBusinessLocation]:
    return [
        GoogleBusinessLocation(
            name=item.get("name", ""),
            title=item.get("title"),
            store_code=item.get("storeCode"),
            address=item.get("storefrontAddress"),
        )
        for item in raw_locations
    ]


async def save_connection(
    *,
    user_email: str,
    google_sub: str | None,
    access_token: str,
    refresh_token: str | None,
    expires_in: int | None,
    accounts: list[GoogleBusinessAccount],
    locations: list[GoogleBusinessLocation],
) -> None:
    expires_at = None
    if expires_in:
        expires_at = (
            datetime.now(timezone.utc) + timedelta(seconds=expires_in)
        ).isoformat()

    payload = {
        "user_email": user_email,
        "google_sub": google_sub,
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_expires_at": expires_at,
        "accounts": [account.model_dump() for account in accounts],
        "locations": [location.model_dump() for location in locations],
        "connected_at": datetime.now(timezone.utc).isoformat(),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    db = get_supabase()
    db.table(config.SUPABASE_TABLE_GOOGLE_BUSINESS_CONNECTIONS).upsert(
        payload,
        on_conflict="user_email",
    ).execute()


async def get_connection_status(user_email: str) -> GoogleConnectStatusResponse:
    db = get_supabase()
    result = (
        db.table(config.SUPABASE_TABLE_GOOGLE_BUSINESS_CONNECTIONS)
        .select("user_email, accounts, locations")
        .eq("user_email", user_email)
        .limit(1)
        .execute()
    )

    row = _first_row(result.data)
    if not row:
        return GoogleConnectStatusResponse(connected=False)

    accounts = cast(list[Any], row.get("accounts") or [])
    locations = cast(list[Any], row.get("locations") or [])
    return GoogleConnectStatusResponse(
        connected=True,
        user_email=str(row.get("user_email")),
        account_count=len(accounts),
        location_count=len(locations),
    )


async def list_accounts(user_email: str) -> list[GoogleBusinessAccount]:
    db = get_supabase()
    result = (
        db.table(config.SUPABASE_TABLE_GOOGLE_BUSINESS_CONNECTIONS)
        .select("accounts")
        .eq("user_email", user_email)
        .limit(1)
        .execute()
    )

    row = _first_row(result.data)
    if not row:
        raise HTTPException(
            status_code=404, detail="Google Business Profile not connected"
        )

    return [
        GoogleBusinessAccount(**item)
        for item in cast(list[dict[str, Any]], row.get("accounts") or [])
    ]


async def list_locations(user_email: str) -> list[GoogleBusinessLocation]:
    db = get_supabase()
    result = (
        db.table(config.SUPABASE_TABLE_GOOGLE_BUSINESS_CONNECTIONS)
        .select("locations")
        .eq("user_email", user_email)
        .limit(1)
        .execute()
    )

    row = _first_row(result.data)
    if not row:
        raise HTTPException(
            status_code=404, detail="Google Business Profile not connected"
        )

    return [
        GoogleBusinessLocation(**item)
        for item in cast(list[dict[str, Any]], row.get("locations") or [])
    ]
