-- Migration 000: core tables required before feature-specific migrations.
-- Idempotent — safe to run multiple times on a fresh local PostgreSQL database.

create extension if not exists "pgcrypto";

-- Shared appointment table (aesthetic clinic + real-estate viewings).
create table if not exists appointment (
    appointment_id      text primary key default gen_random_uuid()::text,
    company_name        text,
    company_id          uuid,
    patient_name        text,
    customer_name       text,
    phone_number        text,
    customer_phone      text,
    treatment           text,
    appointment_date    text,
    appointment_time    text,
    appointment_status  text,
    status              text,
    property_id         text,
    service             text,
    created_at          timestamptz default now()
);

-- Admin outreach leads.
create table if not exists leads (
    id         uuid primary key default gen_random_uuid(),
    country    text,
    agency     text,
    ceo        text,
    niche      text,
    email      text,
    status     text not null,
    notes      text,
    created_at timestamptz default now()
);

-- Aesthetic agent conversation history.
create table if not exists messages (
    id                uuid primary key default gen_random_uuid(),
    thread_id         text not null,
    username          text,
    sender            text not null,
    message           text not null,
    agent_paused      boolean default false,
    human_takeover    boolean default false,
    timestamp         timestamptz default now(),
    conversation_mode text default 'DEFAULT'
);
create index if not exists idx_messages_thread_id on messages (thread_id);

-- WhatsApp tenant connections.
create table if not exists whatsapp_connections (
    id                  uuid primary key default gen_random_uuid(),
    company_id          uuid not null,
    phone_number_id     text not null,
    business_account_id text,
    phone_number        text,
    display_name        text,
    access_token        text not null,
    is_active           boolean default true,
    created_at          timestamptz default now(),
    updated_at          timestamptz default now()
);
create index if not exists idx_whatsapp_connections_company
    on whatsapp_connections (company_id);
create unique index if not exists idx_whatsapp_connections_phone_number_id
    on whatsapp_connections (phone_number_id);
