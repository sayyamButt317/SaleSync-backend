from fastapi import APIRouter
from app.api.controller.agent_services import handle_whatsapp_events
from app.meta.privacy_policy import (
    get_privacy_policy,
    get_terms_of_service,
)
from app.meta.whatsapp_webhook import verify_whatsapp_webhook
from app.meta.insta_webhook import (
    handle_webhook as handle_instagram_webhook,
    verify_webhook as verify_instagram_webhook,
)

router = APIRouter()


# ============================================================
# WhatsApp Webhook Verification
# ============================================================
router.add_api_route(
    path="/whatsapp-webhook",
    endpoint=verify_whatsapp_webhook,
    methods=["GET"],
    tags=["Meta"],
    name="verify_whatsapp_webhook",
)


# ============================================================
# WhatsApp Webhook Events
# ============================================================
router.add_api_route(
    path="/whatsapp-webhook",
    endpoint=handle_whatsapp_events,
    methods=["POST"],
    tags=["Meta"],
    name="handle_whatsapp_events",
)

# ============================================================
# Instagram Webhook (e-commerce sales agent)
# ============================================================
router.add_api_route(
    path="/instagram-webhook",
    endpoint=verify_instagram_webhook,
    methods=["GET"],
    tags=["Meta"],
    name="verify_instagram_webhook",
)
router.add_api_route(
    path="/instagram-webhook",
    endpoint=handle_instagram_webhook,
    methods=["POST"],
    tags=["Meta"],
    name="handle_instagram_webhook",
)

# ============================================================
# Meta Verification / Callback (Instagram DMs)
# Meta webhook URL: https://salesync-eta.vercel.app/api/meta/meta
# Requires this FastAPI app to be what serves that host (or a proxy to it).
# ============================================================
router.add_api_route(
    path="/meta",
    endpoint=verify_instagram_webhook,
    methods=["GET"],
    tags=["Meta"],
    name="verify_meta",
)
router.add_api_route(
    path="/meta",
    endpoint=handle_instagram_webhook,
    methods=["POST"],
    tags=["Meta"],
    name="handle_meta_instagram_webhook",
)
# ============================================================
# Privacy Policy
# ============================================================

router.add_api_route(
    path="/privacy-policy",
    endpoint=get_privacy_policy,
    methods=["GET"],
    tags=["Meta"],
    name="privacy_policy",
)
# ============================================================
# Terms of Service
# ============================================================
router.add_api_route(
    path="/terms-of-service",
    endpoint=get_terms_of_service,
    methods=["GET"],
    tags=["Meta"],
    name="terms_of_service",
)
