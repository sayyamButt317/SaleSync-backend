from pydantic import BaseModel, Field


class ClinicServiceCreate(BaseModel):
    company_id: str | None = Field(
        default=None,
        description="businessDetails UUID (or tenant_id; resolved server-side)",
    )
    company_name: str | None = Field(
        default=None,
        description="Clinic brand name, e.g. Marina AI / Aesthetica",
    )
    name: str = Field(min_length=1, description="Service name, e.g. Botox")
    aliases: list[str] = Field(
        default_factory=list,
        description="Alternate names customers might use",
    )
    category: str | None = None
    price: float | None = Field(default=None, ge=0)
    currency: str = Field(default="PKR")
    duration_minutes: int | None = Field(default=None, ge=1)
    description: str | None = None
    is_active: bool = True


class ClinicServiceUpdate(BaseModel):
    name: str | None = None
    aliases: list[str] | None = None
    category: str | None = None
    price: float | None = Field(default=None, ge=0)
    currency: str | None = None
    duration_minutes: int | None = Field(default=None, ge=1)
    description: str | None = None
    is_active: bool | None = None
