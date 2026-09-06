from typing import Any, cast
import re
import psycopg2
from fastapi import HTTPException, status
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
from app.db.connection import get_db, get_supabase
from app.service.auth.auth import create_access_token, get_password_hash, verify_password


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
    db = get_db()
    rows = db.fetchall(
        "SELECT id FROM tenants WHERE slug = %s LIMIT 1",
        [slug],
    )
    return bool(rows)


async def GetTenantBySlug(slug: str) -> Tenant:
    supabase = get_supabase()
    result = (
        supabase.table(config.SUPABASE_TABLE_TENANTS)
        .select("id, name, slug, is_active")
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
    if not row.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant is inactive",
        )
    return Tenant(
        id=str(row["id"]),
        name=str(row["name"]),
        slug=str(row["slug"]),
        is_active=bool(row.get("is_active", True)),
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
    db = get_db()
    rows = db.fetchall(
        """
        SELECT id, email, hashed_password, full_name, role, tenant_id, is_active
        FROM users
        WHERE email = %s AND tenant_id IS NOT NULL
        LIMIT 1
        """,
        [email],
    )
    return _validate_user_row(_first_row(rows), allowed_roles)


async def GetTenantById(tenant_id: str) -> Tenant:
    db = get_db()
    rows = db.fetchall(
        """
        SELECT id, name, slug, is_active
        FROM tenants
        WHERE id = %s
        LIMIT 1
        """,
        [tenant_id],
    )
    row = _first_row(rows)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Tenant not found",
        )
    if not row.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tenant is inactive",
        )
    return Tenant(
        id=str(row["id"]),
        name=str(row["name"]),
        slug=str(row["slug"]),
        is_active=bool(row.get("is_active", True)),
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
    user = await GetUserByEmail(
        email=payload.email,
        allowed_roles={UserRole.USER, UserRole.ADMIN},
    )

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

    tenant = await GetTenantById(str(tenant_id))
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
    db = get_db()
    try:
        rows = db.fetchall(
            """
            WITH new_tenant AS (
                INSERT INTO tenants (name, slug)
                VALUES (%s, %s)
                RETURNING id, name, slug
            ),
            new_business AS (
                INSERT INTO "businessDetails" (
                    brand_name, niche, email, phone, whatsapp_number
                )
                SELECT
                    t.name,
                    %s,
                    %s,
                    %s,
                    %s
                FROM new_tenant t
                RETURNING id
            ),
            new_user AS (
                INSERT INTO users (
                    tenant_id, email, hashed_password, full_name, role, is_active
                )
                SELECT
                    t.id,
                    %s,
                    %s,
                    %s,
                    'admin',
                    true
                FROM new_tenant t
                RETURNING id, email, full_name
            )
            SELECT
                t.id AS tenant_id,
                t.name AS company_name,
                t.slug AS tenant_slug,
                b.id AS company_id,
                u.id AS admin_user_id,
                u.email AS admin_email,
                u.full_name AS admin_full_name
            FROM new_tenant t
            CROSS JOIN new_business b
            CROSS JOIN new_user u
            """,
            [
                payload.company_name,
                slug,
                payload.niche,
                payload.company_email,
                payload.phone,
                payload.whatsapp_number,
                payload.company_email,
                hashed_password,
                payload.company_full_name,
            ],
        )
    except psycopg2.IntegrityError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Company or admin email already exists",
        ) from exc

    row = _first_row(rows)
    if not row:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to register company",
        )

    tenant_id = str(row["tenant_id"])
    tenant_slug = str(row["tenant_slug"])
    admin_user_id = str(row["admin_user_id"])
    admin_email = str(row["admin_email"])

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
        company_name=str(row["company_name"]),
        company_id=str(row["company_id"]),
        admin_full_name=row.get("admin_full_name"),
    )