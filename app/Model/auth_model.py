from enum import Enum
import re
from pydantic import BaseModel, Field, field_validator


class UserRole(str, Enum):
    USER = "user"
    ADMIN = "admin"
    SUPER_ADMIN = "super_admin"


class LoginRequest(BaseModel):
    email: str = Field(description="User email")
    password: str = Field(min_length=6)


class AdminLoginRequest(BaseModel):
    email: str = Field(description="Admin email")
    password: str = Field(min_length=6)
    tenant_slug: str | None = Field(
        default=None,
        description="Required for tenant admins. Omit for super_admin.",
    )


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    role: UserRole
    tenant_id: str | None = None
    tenant_slug: str | None = None
    tenant_name: str | None = None


class TokenPayload(BaseModel):
    sub: str
    user_id: str
    role: UserRole
    tenant_id: str | None = None
    tenant_slug: str | None = None
    auth_method: str = "password"


class AuthUser(BaseModel):
    id: str
    email: str
    role: UserRole
    tenant_id: str | None = None
    tenant_slug: str | None = None
    tenant_name: str | None = None
    full_name: str | None = None
    is_active: bool = True


class Tenant(BaseModel):
    id: str
    name: str
    slug: str
    is_active: bool = True


class CreateUserRequest(BaseModel):
    email: str = Field(description="User email")
    password: str = Field(min_length=6)
    full_name: str | None = None
    tenant_slug: str = Field(description="Tenant identifier, e.g. acme-clinic")
    role: UserRole = Field(default=UserRole.USER, description="user or admin")


class CreateUserResponse(BaseModel):
    id: str
    email: str
    role: UserRole
    full_name: str | None = None
    tenant_id: str
    tenant_slug: str
    tenant_name: str
    is_active: bool = True


class RegisterCompanyRequest(BaseModel):
    company_name: str = Field(min_length=2, description="Display name of the company")
    company_slug: str | None = Field(
        default=None,
        description="URL-safe tenant id (e.g. acme-clinic). Auto-generated if omitted.",
    )
    company_email: str = Field(description="Admin login email")
    company_password: str = Field(min_length=6)
    company_full_name: str | None = None
    niche: str | None = None
    whatsapp_number: str | None = None
    phone: str | None = None

    @field_validator("company_slug")
    @classmethod
    def validate_slug(cls, value: str | None) -> str | None:
        if value is None:
            return None
        slug = value.strip().lower()
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
            raise ValueError(
                "company_slug must be lowercase letters, numbers, and hyphens only"
            )
        return slug


class RegisterCompanyResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user_id: str
    email: str
    role: UserRole
    tenant_id: str
    tenant_slug: str
    company_name: str
    company_id: str
    admin_full_name: str | None = None
