-- Ensure public.users exists for multi-tenant auth (tenants may already exist).
-- Run this in the Supabase SQL Editor:
-- https://supabase.com/dashboard/project/cyuwzclhbcpkrmjojaoy/sql

create extension if not exists "pgcrypto";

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

alter table public.users enable row level security;

drop policy if exists "Allow all on users" on public.users;
create policy "Allow all on users" on public.users for all using (true) with check (true);

-- Optional seed (password: Password123!)
insert into public.users (tenant_id, email, hashed_password, full_name, role)
select t.id, 'admin@acme.com', '$2b$12$ZD9IjYXt7Pr3YLFwBveTGO8fmj/Ri92ziaC4D.9QAZz38RK.SWcwu', 'Tenant Admin', 'admin'
from public.tenants t
where t.slug = 'acme-clinic'
on conflict (tenant_id, email) do nothing;

insert into public.users (tenant_id, email, hashed_password, full_name, role)
select null, 'superadmin@salesync.com', '$2b$12$ZD9IjYXt7Pr3YLFwBveTGO8fmj/Ri92ziaC4D.9QAZz38RK.SWcwu', 'Super Admin', 'super_admin'
where not exists (
  select 1 from public.users where email = 'superadmin@salesync.com' and role = 'super_admin'
);
