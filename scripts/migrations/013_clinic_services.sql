-- Migration 013: per-company aesthetic clinic services catalog.
-- Used by the aesthetic agent for pricing / treatment / info answers.

create table if not exists public.clinic_services (
    id                uuid primary key default gen_random_uuid(),
    company_id        uuid,
    company_name      text not null,
    name              text not null,
    aliases           text[] default '{}',
    category          text,
    price             numeric(12, 2),
    currency          text default 'PKR',
    duration_minutes  integer,
    description       text,
    is_active         boolean default true,
    created_at        timestamptz default now(),
    updated_at        timestamptz default now()
);

create index if not exists idx_clinic_services_company_id
    on public.clinic_services (company_id);

create index if not exists idx_clinic_services_company_name
    on public.clinic_services (company_name);

create index if not exists idx_clinic_services_name_lower
    on public.clinic_services (lower(name));

alter table public.clinic_services enable row level security;

drop policy if exists "Allow all on clinic_services" on public.clinic_services;
create policy "Allow all on clinic_services"
    on public.clinic_services
    for all
    using (true)
    with check (true);
