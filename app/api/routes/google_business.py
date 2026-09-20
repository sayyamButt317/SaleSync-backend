from typing import Annotated, Any
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from app.Model.auth_model import AuthUser, UserRole
from app.agents.googlereview.State.reviewstate import GoogleReviewRequest
from app.agents.googlereview.invoke.googlereview_invoke import GoogleReviewInvoke
from app.agents.googlereview.schema.review_schema import (
    GoogleAuthCallbackResponse,
    GoogleBusinessAccount,
    GoogleBusinessLocation,
    GoogleBusinessReview,
    GoogleConnectStatusResponse,
    GoogleReviewsSyncRequest,
)
from app.config.credentials_config import config
from app.service.auth.auth import create_access_token, get_current_user
from app.service.google.business_profile import (
    fetch_google_accounts,
    fetch_google_locations,
    get_connection_status,
    get_google_oauth_client,
    list_accounts,
    list_locations,
    list_reviews_for_user,
    map_accounts,
    map_locations,
    save_connection,
)

router = APIRouter()


@router.get("/connect-google-business")
async def connect_google_business(request: Request):
    """Start Google OAuth to connect a Business Profile."""
    google = get_google_oauth_client()
    return await google.authorize_redirect(
        request,
        config.GOOGLE_REDIRECT_URI,
        access_type="offline",
        prompt="consent",
    )


@router.get("/callback", response_model=GoogleAuthCallbackResponse)
async def google_business_callback(request: Request):
    """OAuth callback — stores tokens and linked accounts/locations."""
    google = get_google_oauth_client()
    try:
        token = await google.authorize_access_token(request)
    except Exception as exc:
        raise HTTPException(
            status_code=400,
            detail=f"Google OAuth failed: {exc}",
        ) from exc

    user_info: dict[str, Any] = token.get("userinfo") or {}
    user_email = user_info.get("email")
    google_sub = user_info.get("sub")

    if not user_email:
        raise HTTPException(
            status_code=400, detail="Google account email not available"
        )

    access_token = token.get("access_token")
    if not access_token:
        raise HTTPException(status_code=400, detail="Google access token missing")

    raw_accounts = await fetch_google_accounts(access_token)
    accounts = map_accounts(raw_accounts)

    locations: list[GoogleBusinessLocation] = []
    for account in accounts:
        account_locations = await fetch_google_locations(access_token, account.name)
        locations.extend(map_locations(account_locations))

    await save_connection(
        user_email=user_email,
        google_sub=google_sub,
        access_token=access_token,
        refresh_token=token.get("refresh_token"),
        expires_in=token.get("expires_in"),
        accounts=accounts,
        locations=locations,
    )

    app_token = create_access_token(
        user_id=google_sub or user_email,
        email=user_email,
        role=UserRole.ADMIN,
        auth_method="google_business",
    )

    return GoogleAuthCallbackResponse(
        access_token=app_token,
        user_email=user_email,
        accounts=accounts,
        locations=locations,
    )


@router.get("/status", response_model=GoogleConnectStatusResponse)
async def google_business_status(
    current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """Check whether the current user has a connected Google Business Profile."""
    return await get_connection_status(current_user.email)


@router.get("/accounts", response_model=list[GoogleBusinessAccount])
async def google_business_accounts(
    current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """List Google Business accounts for the connected user."""
    return await list_accounts(current_user.email)


@router.get("/locations", response_model=list[GoogleBusinessLocation])
async def google_business_locations(
    current_user: Annotated[AuthUser, Depends(get_current_user)],
):
    """List Google Business locations for the connected user."""
    return await list_locations(current_user.email)


@router.get("/reviews", response_model=list[GoogleBusinessReview])
async def google_business_reviews(
    current_user: Annotated[AuthUser, Depends(get_current_user)],
    location_id: str | None = Query(
        default=None,
        description="Optional location resource name, e.g. locations/123",
    ),
):
    """Fetch live Google Business Profile reviews for the connected account."""
    return await list_reviews_for_user(current_user.email, location_id=location_id)


@router.post("/reviews/sync")
async def google_business_reviews_sync(
    current_user: Annotated[AuthUser, Depends(get_current_user)],
    payload: GoogleReviewsSyncRequest,
):
    """Pull reviews from Google and optionally run the review agent on each."""
    reviews = await list_reviews_for_user(
        current_user.email,
        location_id=payload.location_id,
    )
    # Prefer unanswered reviews first, then newest.
    reviews_sorted = sorted(
        reviews,
        key=lambda r: (r.reply_comment is not None, r.review_created_at),
        reverse=False,
    )
    selected = reviews_sorted[: payload.limit]

    agent_results: list[dict[str, Any]] = []
    if payload.run_agent:
        for review in selected:
            if review.reply_comment:
                agent_results.append(
                    {
                        "review_id": review.review_id,
                        "skipped": True,
                        "reason": "already_replied",
                    }
                )
                continue
            result = await GoogleReviewInvoke(
                GoogleReviewRequest(
                    review_id=review.review_id,
                    business_id=review.business_id,
                    location_id=review.location_id,
                    review_text=review.review_text,
                    rating=review.rating,
                    review_created_at=review.review_created_at,
                    reviewer_name=review.reviewer_name,
                    business_name=payload.business_name
                    or review.location_title
                    or "Business",
                    business_type=payload.business_type,
                    brand_tone=payload.brand_tone,
                    user_email=current_user.email,
                    review_name=review.review_name,
                )
            )
            agent_results.append(
                {
                    "review_id": review.review_id,
                    "skipped": False,
                    "result": result,
                }
            )

    return {
        "fetched": len(reviews),
        "processed": len(selected),
        "reviews": selected,
        "agent_results": agent_results,
    }
