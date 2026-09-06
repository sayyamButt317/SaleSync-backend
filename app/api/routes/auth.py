from typing import Annotated
from fastapi import APIRouter, Depends
from app.Model.auth_model import (
    AdminLoginRequest,
    AuthUser,
    CreateUserRequest,
    CreateUserResponse,
    LoginRequest,
    RegisterCompanyRequest,
    RegisterCompanyResponse,
    TokenResponse,
)
from app.api.controller.auth_controller import (
    CreateUser,
    get_me,
    login_admin,
    login_user,
    RegisterCompany,
)
from app.service.auth.auth import get_current_admin, get_current_user

router = APIRouter()


@router.post("/company/login", response_model=TokenResponse)
async def user_login(payload: LoginRequest):
    """Company login with email + password. Resolves tenant from the user record."""
    return await login_user(payload)


@router.post("/admin/login", response_model=TokenResponse)
async def admin_login(payload: AdminLoginRequest):
    """Tenant admin login (with tenant_slug) or super_admin login (no tenant_slug)."""
    return await login_admin(payload)


@router.post("/company/register", response_model=RegisterCompanyResponse)
async def company_register(payload: RegisterCompanyRequest):
    """Register a new company (tenant + business profile + admin user)."""
    return await RegisterCompany(payload)


@router.post("/users", response_model=CreateUserResponse)
async def create_user_endpoint(
    payload: CreateUserRequest,
    current_user: Annotated[AuthUser, Depends(get_current_admin)],
):
    """Create a new user in a tenant. Requires admin or super_admin access."""
    return await CreateUser(payload, current_user)


@router.get("/me", response_model=AuthUser)
async def me(current_user: Annotated[AuthUser, Depends(get_current_user)]):
    """Return the authenticated user and tenant context from JWT."""
    return await get_me(current_user)
