-- Multi-tenant auth tables for Salesync
-- Run in Supabase SQL Editor

create extension if not exists "pgcrypto";

create table if not exists public.tenants (
  id uuid primary key default gen_random_uuid(),
  name text not null,
  slug text not null unique,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create table if not exists public.users (
  id uuid primary key default gen_random_uuid(),
  tenant_id uuid references public.tenants(id) on delete cascade,
  email text not null,
  hashed_password text not null,
  full_name text,
  role text not null check (role in ('user', 'admin', 'super_admin')),
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (tenant_id, email)
);

create index if not exists idx_users_email on public.users (email);
create index if not exists idx_users_tenant_id on public.users (tenant_id);

alter table public.tenants enable row level security;
alter table public.users enable row level security;

create policy "Allow all on tenants" on public.tenants for all using (true) with check (true);
create policy "Allow all on users" on public.users for all using (true) with check (true);

-- Password for all seed users: Password123!

insert into public.tenants (name, slug)
values ('Acme Clinic', 'acme-clinic')
on conflict (slug) do nothing;

insert into public.users (tenant_id, email, hashed_password, full_name, role)
select t.id, 'user@acme.com', '$2b$12$ZD9IjYXt7Pr3YLFwBveTGO8fmj/Ri92ziaC4D.9QAZz38RK.SWcwu', 'Tenant User', 'user'
from public.tenants t where t.slug = 'acme-clinic'
on conflict (tenant_id, email) do nothing;

insert into public.users (tenant_id, email, hashed_password, full_name, role)
select t.id, 'admin@acme.com', '$2b$12$ZD9IjYXt7Pr3YLFwBveTGO8fmj/Ri92ziaC4D.9QAZz38RK.SWcwu', 'Tenant Admin', 'admin'
from public.tenants t where t.slug = 'acme-clinic'
on conflict (tenant_id, email) do nothing;

insert into public.users (tenant_id, email, hashed_password, full_name, role)
select null, 'superadmin@salesync.com', '$2b$12$ZD9IjYXt7Pr3YLFwBveTGO8fmj/Ri92ziaC4D.9QAZz38RK.SWcwu', 'Super Admin', 'super_admin'
where not exists (
  select 1 from public.users where email = 'superadmin@salesync.com' and role = 'super_admin'
);
