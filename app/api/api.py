from fastapi import APIRouter
from app.api.routes.admin import router as admin_router
from app.api.routes.agents import router as agents_router
from app.api.routes.auth import router as auth_router
from app.api.routes.company import router as company_router
from app.api.routes.google_business import router as google_business_router
from app.api.routes.meta import router as meta_router
from app.api.routes.websocket import router as websocket_router

api_router = APIRouter()

api_router.include_router(auth_router, prefix="/api/auth", tags=["Auth"])
api_router.include_router(meta_router, prefix="/api/meta", tags=["Meta"])
api_router.include_router(admin_router, prefix="/api/admin", tags=["Admin"])
api_router.include_router(agents_router, prefix="/api/agents", tags=["Agents"])
api_router.include_router(company_router, prefix="/api/company", tags=["Company"])
api_router.include_router(
    google_business_router,
    prefix="/api/google/business",
    tags=["Google Business"],
)
api_router.include_router(websocket_router, prefix="/api/ws", tags=["WebSocket"])
