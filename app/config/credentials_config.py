import os
from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()


def env(key: str, default: str = "") -> str:
    return os.getenv(key, default)

class Config(BaseModel):
    # Supabase (primary database)
    SUPABASE_URL: str = Field(default=env("SUPABASE_URL"))
    SUPABASE_KEY: str = Field(
        default=env("SUPABASE_SERVICE_ROLE_KEY")
        or env("SUPABASE_KEY")
        or env("SUPABASE_ANON_KEY")
    )

    DATABASE_URL: str = Field(default=env("DATABASE_URL", ""))
    DB_HOST: str = Field(default=env("DB_HOST", ""))
    DB_PORT: int = Field(default=int(env("DB_PORT", "5432") or "5432"))
    DB_NAME: str = Field(default=env("DB_NAME", ""))
    DB_USER: str = Field(default=env("DB_USER", ""))
    DB_PASSWORD: str = Field(default=env("DB_PASSWORD", ""))

    OPENAI_API_KEY: str = Field(default=env("OPENAI_API_KEY"))
    OPENAI_MODEL_NAME: str = Field(default=env("OPENAI_MODEL_NAME"))
    PORT: int = Field(default=int(env("PORT", "8000")))

    RECIPENT_NUMBER: str = Field(default=env("RECIPENT_NUMBER"))
    WHATSAPP_PHONE_NUMBER: str = Field(default=env("WHATSAPP_PHONE_NUMBER"))
    META_APP_ID: str = Field(default=env("META_APP_ID"))
    META_WHATSAP_APP_SECRET: str = Field(default=env("META_WHATSAP_APP_SECRET"))
    META_WHATSAPP_ACCESSSTOKEN: str = Field(default=env("META_WHATSAPP_ACCESSSTOKEN"))
    WHATSAPP_BUSSINESS_ACCOUNT_ID: str = Field(
        default=env("WHATSAPP_BUSSINESS_ACCOUNT_ID")
    )
    WHATSAPP_GRAPH_API_VERSION: str = Field(default=env("WHATSAPP_GRAPH_API_VERSION"))

    LANGFUSE_SECRET_KEY: str = Field(default=env("LANGFUSE_SECRET_KEY"))
    LANGFUSE_PUBLIC_KEY: str = Field(default=env("LANGFUSE_PUBLIC_KEY"))
    LANGFUSE_BASE_URL: str = Field(default=env("LANGFUSE_BASE_URL"))

    META_VERIFY_TOKEN: str = Field(default=env("META_VERIFY_TOKEN"))
    META_APP_SECRET: str = Field(default=env("META_APP_SECRET"))
    PAGE_ACCESS_TOKEN: str = Field(default=env("PAGE_ACCESS_TOKEN"))

    REDIS_URL: str = Field(default=env("REDIS_URL"))
    # Keep OFF on Redis Cloud Essentials — aesthetic STM uses Supabase instead.
    ENABLE_REDIS_CHECKPOINT: str = Field(
        default=env("ENABLE_REDIS_CHECKPOINT", "false")
    )
    MESSAGE_FROM: str = Field(default=env("MESSAGE_FROM"))

    SUPABASE_TABLE_BUSINESS_DETAILS: str = Field(
        default=env("SUPABASE_TABLE_BUSINESS_DETAILS", "businessDetails")
    )
    SUPABASE_TABLE_LEADS: str = Field(default=env("SUPABASE_TABLE_LEADS", "leads"))
    SUPABASE_TABLE_APPOINTMENT: str = Field(default=env("SUPABASE_TABLE_APPOINTMENT", "appointment"))
    DEFAULT_COMPANY_NAME: str = Field(
        default=env("DEFAULT_COMPANY_NAME", "Marina AI")
    )
    SUPABASE_TABLE_PROPERTIES: str = Field(default=env("SUPABASE_TABLE_PROPERTIES", "properties"))
    SUPABASE_TABLE_QUALIFIED_LEADS: str = Field(
        default=env("SUPABASE_TABLE_QUALIFIED_LEADS", "qualified_leads")
    )
    SUPABASE_TABLE_AESTHETIC_MESSAGES: str = Field(
        default=env("SUPABASE_TABLE_AESTHETIC_MESSAGES", "aesthetic_messages")
    )
    SUPABASE_TABLE_CLINIC_SERVICES: str = Field(
        default=env("SUPABASE_TABLE_CLINIC_SERVICES", "clinic_services")
    )

    REDIS_PORT: int = Field(default=int(env("REDIS_PORT", "6379")))
    REDIS_USERNAME: str = Field(default=env("REDIS_USERNAME", "default"))
    REDIS_PASSWORD: str = Field(default=env("REDIS_PASSWORD", ""))

    GOOGLE_CLIENT_ID: str = Field(default=env("GOOGLE_CLIENT_ID"))
    GOOGLE_CLIENT_SECRET: str = Field(default=env("GOOGLE_CLIENT_SECRET"))
    GOOGLE_REDIRECT_URI: str = Field(
        default=env("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/google/business/callback")
    )
    SECRET_KEY: str = Field(default=env("SECRET_KEY"))
    ALGORITHM: str = Field(default=env("ALGORITHM", "HS256"))
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(
        default=int(env("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    )
    SUPABASE_TABLE_GOOGLE_BUSINESS_CONNECTIONS: str = Field(
        default=env("SUPABASE_TABLE_GOOGLE_BUSINESS_CONNECTIONS", "google_business_connections")
    )
    SUPABASE_TABLE_GOOGLE_REVIEWS: str = Field(
        default=env("SUPABASE_TABLE_GOOGLE_REVIEWS", "google_reviews")
    )
    SUPABASE_TABLE_TENANTS: str = Field(
        default=env("SUPABASE_TABLE_TENANTS", "tenants")
    )
    SUPABASE_TABLE_USERS: str = Field(
        default=env("SUPABASE_TABLE_USERS", "users")
    )
    INSTAGRAM_APP_ID: str = Field(default=env("INSTAGRAM_APP_ID"))
    INSTAGRAM_APP_SECRET: str = Field(default=env("INSTAGRAM_APP_SECRET"))
    INSTAGRAM_REDIRECT_URL: str = Field(default=env("INSTAGRAM_REDIRECT_URL"))
    INSTAGRAM_ACCESS_TOKEN: str = Field(default=env("INSTAGRAM_ACCESS_TOKEN"))
    INSTAGRAM_SESSIONID: str = Field(default=env("INSTAGRAM_SESSIONID"))
    IG_GRAPH_API_VERSION: str = Field(default=env("IG_GRAPH_API_VERSION"))
    IG_BUSINESS_ID: str = Field(default=env("IG_BUSINESS_ID"))
    IG_USER_ID: str = Field(default=env("IG_USER_ID"))
    INSTAPAGE_ACCESS_TOKEN: str = Field(default=env("INSTAPAGE_ACCESS_TOKEN"))

config = Config()
