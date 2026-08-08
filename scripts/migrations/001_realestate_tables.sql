-- Migration 001: real-estate agent tables
-- Idempotent (safe to run multiple times, safe on a shared DB).
-- Adds the two tables the real-estate agent needs plus a column on `appointment`
-- for property viewings. Does NOT touch existing data.

-- 1. Property inventory the agent matches buyers against (tenant-scoped).
create table if not exists properties (
    property_id   text primary key default gen_random_uuid()::text,
    company_name  text not null,
    property_type text,
    bedrooms      text,
    area          text,
    location      text,
    price         numeric,
    status        text default 'available',
    description   text,
    images        jsonb default '[]'::jsonb,
    created_at    timestamptz default now()
);
create index if not exists idx_properties_company on properties (company_name);
create index if not exists idx_properties_filter  on properties (company_name, bedrooms, price);

-- 2. Buyers qualified by the real-estate agent (full BANT profile + tier).
create table if not exists qualified_leads (
    lead_id       text primary key default gen_random_uuid()::text,
    company_name  text not null,
    buyer_name    text,
    phone_number  text,
    language      text,
    budget        text,
    investor_type text,
    bedrooms      text,
    area          text,
    move_timeline text,
    financing     text,
    lead_tier     text,
    lead_score    numeric,
    matched_count int,
    created_at    timestamptz default now()
);
create index if not exists idx_qleads_company on qualified_leads (company_name);
create index if not exists idx_qleads_tier    on qualified_leads (company_name, lead_tier);

-- 3. Allow the shared `appointment` table to hold property-viewing bookings.
alter table appointment add column if not exists property_id text;
