from datetime import datetime, timedelta, timezone
from typing import Any, cast
import httpx
from authlib.integrations.starlette_client import OAuth
from authlib.integrations.starlette_client.apps import StarletteOAuth2App
from fastapi import HTTPException
from app.agents.googlereview.schema.review_schema import (
    GoogleBusinessAccount,
    GoogleBusinessLocation,
    GoogleBusinessReview,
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
    client_kwargs={
        "scope": " ".join(GOOGLE_BUSINESS_SCOPES),
        "access_type": "offline",
        "prompt": "consent",
    },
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


def _review_parent_name(account_name: str, location_name: str) -> str:
    """Build accounts/{aid}/locations/{lid} for My Business reviews API."""
    if location_name.startswith("accounts/") and "/locations/" in location_name:
        return location_name
    loc = location_name
    if loc.startswith("locations/"):
        return f"{account_name}/{loc}"
    return f"{account_name}/locations/{loc}"


def map_reviews(
    raw_reviews: list[dict[str, Any]],
    *,
    business_id: str,
    location_id: str,
    location_title: str | None = None,
) -> list[GoogleBusinessReview]:
    mapped: list[GoogleBusinessReview] = []
    for item in raw_reviews:
        reviewer = item.get("reviewer") or {}
        star = str(item.get("starRating") or "").upper()
        rating_map = {
            "ONE": 1,
            "TWO": 2,
            "THREE": 3,
            "FOUR": 4,
            "FIVE": 5,
        }
        rating = rating_map.get(star)
        if rating is None:
            try:
                rating = int(item.get("starRating") or 0)
            except (TypeError, ValueError):
                rating = 0
        if rating < 1 or rating > 5:
            continue

        review_name = str(item.get("name") or "")
        review_id = (
            review_name.split("/")[-1]
            if review_name
            else str(item.get("reviewId") or "")
        )
        if not review_id:
            continue

        create_time = str(item.get("createTime") or item.get("updateTime") or "")
        mapped.append(
            GoogleBusinessReview(
                review_id=review_id,
                review_name=review_name or None,
                business_id=business_id,
                location_id=location_id,
                location_title=location_title,
                reviewer_name=reviewer.get("displayName"),
                review_text=str(item.get("comment") or "").strip() or "(no comment)",
                rating=rating,
                review_created_at=create_time
                or datetime.now(timezone.utc).isoformat(),
                reply_comment=((item.get("reviewReply") or {}).get("comment")),
            )
        )
    return mapped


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


async def get_connection_row(user_email: str) -> dict[str, Any]:
    db = get_supabase()
    result = (
        db.table(config.SUPABASE_TABLE_GOOGLE_BUSINESS_CONNECTIONS)
        .select("*")
        .eq("user_email", user_email)
        .limit(1)
        .execute()
    )
    row = _first_row(result.data)
    if not row:
        raise HTTPException(
            status_code=404, detail="Google Business Profile not connected"
        )
    return row


async def _refresh_access_token(refresh_token: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": config.GOOGLE_CLIENT_ID,
                "client_secret": config.GOOGLE_CLIENT_SECRET,
                "refresh_token": refresh_token,
                "grant_type": "refresh_token",
            },
        )
    if response.status_code != 200:
        raise HTTPException(
            status_code=401,
            detail=f"Failed to refresh Google token: {response.text}",
        )
    return response.json()


async def get_valid_access_token(user_email: str) -> str:
    row = await get_connection_row(user_email)
    access_token = str(row.get("access_token") or "")
    refresh_token = row.get("refresh_token")
    expires_at_raw = row.get("token_expires_at")

    needs_refresh = False
    if expires_at_raw:
        try:
            expires_at = datetime.fromisoformat(
                str(expires_at_raw).replace("Z", "+00:00")
            )
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            needs_refresh = expires_at <= datetime.now(timezone.utc) + timedelta(
                minutes=2
            )
        except ValueError:
            needs_refresh = True

    if not needs_refresh and access_token:
        return access_token

    if not refresh_token:
        if access_token:
            return access_token
        raise HTTPException(
            status_code=401,
            detail="Google token expired. Reconnect Google Business Profile.",
        )

    token_payload = await _refresh_access_token(str(refresh_token))
    new_access = str(token_payload.get("access_token") or "")
    if not new_access:
        raise HTTPException(
            status_code=401, detail="Google refresh returned no access token"
        )

    expires_in = token_payload.get("expires_in")
    expires_at = None
    if expires_in:
        expires_at = (
            datetime.now(timezone.utc) + timedelta(seconds=int(expires_in))
        ).isoformat()

    db = get_supabase()
    db.table(config.SUPABASE_TABLE_GOOGLE_BUSINESS_CONNECTIONS).update(
        {
            "access_token": new_access,
            "token_expires_at": expires_at,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    ).eq("user_email", user_email).execute()
    return new_access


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
    row = await get_connection_row(user_email)
    return [
        GoogleBusinessAccount(**item)
        for item in cast(list[dict[str, Any]], row.get("accounts") or [])
    ]


async def list_locations(user_email: str) -> list[GoogleBusinessLocation]:
    row = await get_connection_row(user_email)
    return [
        GoogleBusinessLocation(**item)
        for item in cast(list[dict[str, Any]], row.get("locations") or [])
    ]


async def fetch_google_reviews(
    access_token: str,
    parent: str,
    *,
    page_size: int = 50,
) -> list[dict[str, Any]]:
    reviews: list[dict[str, Any]] = []
    page_token: str | None = None
    async with httpx.AsyncClient(timeout=45.0) as client:
        while True:
            params: dict[str, Any] = {"pageSize": min(page_size, 50)}
            if page_token:
                params["pageToken"] = page_token
            response = await client.get(
                f"https://mybusiness.googleapis.com/v4/{parent}/reviews",
                headers={"Authorization": f"Bearer {access_token}"},
                params=params,
            )
            if response.status_code != 200:
                raise HTTPException(
                    status_code=response.status_code,
                    detail=(
                        f"Failed to fetch Google reviews for {parent}: "
                        f"{response.text}"
                    ),
                )
            payload = response.json()
            reviews.extend(payload.get("reviews") or [])
            page_token = payload.get("nextPageToken")
            if not page_token:
                break
    return reviews


async def list_reviews_for_user(
    user_email: str,
    *,
    location_id: str | None = None,
) -> list[GoogleBusinessReview]:
    row = await get_connection_row(user_email)
    access_token = await get_valid_access_token(user_email)
    accounts = cast(list[dict[str, Any]], row.get("accounts") or [])
    locations = cast(list[dict[str, Any]], row.get("locations") or [])

    if not accounts:
        raise HTTPException(status_code=400, detail="No Google Business accounts linked")
    if not locations:
        raise HTTPException(status_code=400, detail="No Google Business locations linked")

    selected = locations
    if location_id:
        selected = [
            loc
            for loc in locations
            if loc.get("name") == location_id
            or str(loc.get("name") or "").endswith(f"/{location_id}")
            or str(loc.get("name") or "").endswith(location_id)
        ]
        if not selected:
            raise HTTPException(
                status_code=404, detail=f"Location not found: {location_id}"
            )

    account_name = str(accounts[0].get("name") or "")
    if not account_name:
        raise HTTPException(status_code=400, detail="Google account name missing")

    all_reviews: list[GoogleBusinessReview] = []
    for loc in selected:
        loc_name = str(loc.get("name") or "")
        if not loc_name:
            continue
        parent = _review_parent_name(account_name, loc_name)
        raw = await fetch_google_reviews(access_token, parent)
        all_reviews.extend(
            map_reviews(
                raw,
                business_id=account_name,
                location_id=loc_name,
                location_title=loc.get("title"),
            )
        )
    return all_reviews


async def reply_to_google_review(
    *,
    user_email: str,
    review_name: str,
    comment: str,
) -> dict[str, Any]:
    """Publish a reply. review_name is full resource path."""
    access_token = await get_valid_access_token(user_email)
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.put(
            f"https://mybusiness.googleapis.com/v4/{review_name}/reply",
            headers={"Authorization": f"Bearer {access_token}"},
            json={"comment": comment},
        )
    if response.status_code not in (200, 201):
        raise HTTPException(
            status_code=response.status_code,
            detail=f"Failed to publish Google review reply: {response.text}",
        )
    return response.json()
