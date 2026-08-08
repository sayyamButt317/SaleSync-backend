-- Migration 002: businessDetails table (matches the code's expected name).
--
-- The code / .env use SUPABASE_TABLE_BUSINESS_DETAILS = "businessDetails", but the
-- database historically had a differently-spelled "bussinessDetails" table. This
-- creates the correctly-named table with columns matching the BussinesDetails
-- Pydantic schema so POST /api/admin/create-business-details works. The legacy
-- "bussinessDetails" table (if any) is left untouched.
-- Idempotent; no existing data is modified.

create table if not exists "businessDetails" (
    id                       uuid primary key default gen_random_uuid(),
    brand_name               text,
    brand_description        text,
    brand_website            text,
    niche                    text,
    agent_name               text,
    whatsapp_number          text,
    email                    text,
    phone                    text,
    bussiness_hours          text,
    connect_social_accounts  jsonb default '[]'::jsonb,
    created_at               timestamptz default now()
);
