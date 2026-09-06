from typing import Any, cast
import re
from fastapi import HTTPException, status
from postgrest.exceptions import APIError
from app.Model.auth_model import (
    AdminLoginRequest,
    AuthUser,
    CreateUserRequest,
    CreateUserResponse,
    LoginRequest,
    RegisterCompanyRequest,
    RegisterCompanyResponse,
    Tenant,
    TokenResponse,
    UserRole,
)
from app.config.credentials_config import config
from app.db.connection import get_supabase
from app.service.auth.auth import create_access_token, get_password_hash, verify_password


def _db_unavailable(exc: Exception) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=(
            "Database connection failed. Set SUPABASE_URL and "
            "SUPABASE_SERVICE_ROLE_KEY in the environment. "
            f"Error: {exc}"
        ),
    )


def _first_row(data: list[Any] | None) -> dict[str, Any] | None:
    if not data:
        return None
    row = data[0]
    return cast(dict[str, Any], row) if isinstance(row, dict) else None


def SlugifyCompanyName(name: str) -> str:
    slug = name.strip().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug or "company"


async def _tenant_slug_exists(slug: str) -> bool:
    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_TENANTS)
        .select("id")
        .eq("slug", slug)
        .limit(1)
        .execute()
    )
    return _first_row(result.data) is not None


async def GetTenantBySlug(slug: str) -> Tenant:
    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_TENANTS)
        .select("id, name, slug, status")
        .eq("slug", slug)
        .limit(1)
        .execute()
    )
    row = _first_row(result.data)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Tenant '{slug}' not found",
        )
    is_active = str(row.get("status", "active")).lower() == "active"
    if not is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant is inactive",
        )
    return Tenant(
        id=str(row["id"]),
        name=str(row["name"]),
        slug=str(row["slug"]),
        is_active=is_active,
    )


def _validate_user_row(
    row: dict[str, Any] | None,
    allowed_roles: set[UserRole],
) -> dict[str, Any]:
    if not row:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    if not row.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )
    role = UserRole(str(row.get("role", "user")))
    if role not in allowed_roles:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this portal",
        )
    return row


async def GetUserByEmailAndTenant(
    email: str,
    tenant_id: str | None,
    allowed_roles: set[UserRole],
) -> dict[str, Any]:
    supabase = get_supabase()
    query = (
        supabase.table(config.SUPABASE_TABLE_USERS)
        .select("id, email, hashed_password, full_name, role, tenant_id, is_active")
        .eq("email", email)
    )

    if tenant_id is None:
        query = query.is_("tenant_id", "null")
    else:
        query = query.eq("tenant_id", tenant_id)
    result = query.limit(1).execute()
    return _validate_user_row(_first_row(result.data), allowed_roles)


async def GetUserByEmail(
    email: str,
    allowed_roles: set[UserRole],
) -> dict[str, Any]:
    """Look up a tenant-scoped user by email (company login)."""
    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_USERS)
        .select("id, email, hashed_password, full_name, role, tenant_id, is_active")
        .eq("email", email)
        .not_.is_("tenant_id", "null")
        .limit(1)
        .execute()
    )
    return _validate_user_row(_first_row(result.data), allowed_roles)


async def GetTenantById(tenant_id: str) -> Tenant:
    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_TENANTS)
        .select("id, name, slug, status")
        .eq("id", tenant_id)
        .limit(1)
        .execute()
    )
    row = _first_row(result.data)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )
    is_active = str(row.get("status", "active")).lower() == "active"
    if not is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant is inactive",
        )
    return Tenant(
        id=str(row["id"]),
        name=str(row["name"]),
        slug=str(row["slug"]),
        is_active=is_active,
    )


def BuildTokenResponse(
    user_row: dict[str, Any],
    tenant: Tenant | None,
) -> TokenResponse:
    role = UserRole(str(user_row["role"]))
    token = create_access_token(
        user_id=str(user_row["id"]),
        email=str(user_row["email"]),
        role=role,
        tenant_id=tenant.id if tenant else None,
        tenant_slug=tenant.slug if tenant else None,
    )
    return TokenResponse(
        access_token=token,
        user_id=str(user_row["id"]),
        email=str(user_row["email"]),
        role=role,
        tenant_id=tenant.id if tenant else None,
        tenant_slug=tenant.slug if tenant else None,
        tenant_name=tenant.name if tenant else None,
    )


async def login_user(payload: LoginRequest) -> TokenResponse:
    try:
        user = await GetUserByEmail(
            email=payload.email,
            allowed_roles={UserRole.USER, UserRole.ADMIN},
        )
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        raise _db_unavailable(exc) from exc

    if not verify_password(payload.password, str(user["hashed_password"])):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    tenant_id = user.get("tenant_id")
    if not tenant_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    try:
        tenant = await GetTenantById(str(tenant_id))
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        raise _db_unavailable(exc) from exc

    return BuildTokenResponse(user, tenant)


async def login_admin(payload: AdminLoginRequest) -> TokenResponse:
    if payload.tenant_slug:
        tenant = await GetTenantBySlug(payload.tenant_slug)
        user_row = await GetUserByEmailAndTenant(
            email=payload.email,
            tenant_id=tenant.id,
            allowed_roles={UserRole.ADMIN},
        )
    else:
        tenant = None
        user_row = await GetUserByEmailAndTenant(
            email=payload.email,
            tenant_id=None,
            allowed_roles={UserRole.SUPER_ADMIN},
        )

    if not verify_password(payload.password, str(user_row["hashed_password"])):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    return BuildTokenResponse(user_row, tenant)


async def get_me(current_user: AuthUser) -> AuthUser:
    return current_user


async def Userexists(email: str, tenant_id: str) -> bool:
    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_USERS)
        .select("id")
        .eq("email", email)
        .eq("tenant_id", tenant_id)
        .limit(1)
        .execute()
    )
    return _first_row(result.data) is not None


async def CreateUser(
    payload: CreateUserRequest,
    current_user: AuthUser,
) -> CreateUserResponse:
    if payload.role == UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot create super_admin users via this endpoint",
        )

    tenant = await GetTenantBySlug(payload.tenant_slug)

    if current_user.role == UserRole.ADMIN:
        if current_user.tenant_slug != tenant.slug:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only create users for your own tenant",
            )
        if payload.role != UserRole.USER:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Tenant admins can only create users with role 'user'",
            )

    if await Userexists(payload.email, tenant.id):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this email already exists in the tenant",
        )

    insert_payload = {
        "tenant_id": tenant.id,
        "email": payload.email,
        "hashed_password": get_password_hash(payload.password),
        "full_name": payload.full_name,
        "role": payload.role.value,
        "is_active": True,
    }

    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_USERS)
        .insert(insert_payload)
        .execute()
    )
    row = _first_row(result.data)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create user",
        )

    return CreateUserResponse(
        id=str(row["id"]),
        email=str(row["email"]),
        role=UserRole(str(row["role"])),
        full_name=row.get("full_name"),
        tenant_id=tenant.id,
        tenant_slug=tenant.slug,
        tenant_name=tenant.name,
        is_active=bool(row.get("is_active", True)),
    )


async def RegisterCompany(payload: RegisterCompanyRequest) -> RegisterCompanyResponse:
    slug = payload.company_slug or SlugifyCompanyName(payload.company_name)
    if await _tenant_slug_exists(slug):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Company slug '{slug}' is already taken",
        )

    hashed_password = get_password_hash(payload.company_password)
    supabase = get_supabase()

    try:
        tenant_result = (
            supabase.table(config.SUPABASE_TABLE_TENANTS)
            .insert({"name": payload.company_name, "slug": slug})
            .execute()
        )
        tenant_row = _first_row(tenant_result.data)
        if not tenant_row:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create tenant",
            )

        tenant_id = str(tenant_row["id"])
        tenant_slug = str(tenant_row["slug"])
        company_name = str(tenant_row["name"])

        business_result = (
            supabase.table(config.SUPABASE_TABLE_BUSINESS_DETAILS)
            .insert(
                {
                    "brand_name": payload.company_name,
                    "niche": payload.niche,
                    "email": payload.company_email,
                    "phone": payload.phone,
                    "whatsapp_number": payload.whatsapp_number,
                }
            )
            .execute()
        )
        business_row = _first_row(business_result.data)
        if not business_row:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create business profile",
            )

        user_result = (
            supabase.table(config.SUPABASE_TABLE_USERS)
            .insert(
                {
                    "tenant_id": tenant_id,
                    "email": payload.company_email,
                    "hashed_password": hashed_password,
                    "full_name": payload.company_full_name,
                    "role": UserRole.ADMIN.value,
                    "is_active": True,
                }
            )
            .execute()
        )
        user_row = _first_row(user_result.data)
        if not user_row:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to create admin user",
            )
    except APIError as exc:
        message = str(getattr(exc, "message", "") or exc)
        code = getattr(exc, "code", None) or ""
        if "users" in message and ("schema cache" in message or code == "PGRST205"):
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=(
                    "Supabase table public.users is missing. "
                    "Run app/db/migrations/001_multi_tenant_auth.sql "
                    "in the Supabase SQL Editor."
                ),
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Company registration conflict: {message}",
        ) from exc

    admin_user_id = str(user_row["id"])
    admin_email = str(user_row["email"])

    access_token = create_access_token(
        user_id=admin_user_id,
        email=admin_email,
        role=UserRole.ADMIN,
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
    )

    return RegisterCompanyResponse(
        access_token=access_token,
        user_id=admin_user_id,
        email=admin_email,
        role=UserRole.ADMIN,
        tenant_id=tenant_id,
        tenant_slug=tenant_slug,
        company_name=company_name,
        company_id=str(business_row["id"]),
        admin_full_name=user_row.get("full_name"),
    )
