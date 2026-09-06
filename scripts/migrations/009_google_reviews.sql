-- Migration 009: Google review agent tables

create table if not exists public.google_reviews (
  review_id text primary key,
  business_id text not null,
  location_id text not null,
  reviewer_name text,
  review_text text not null,
  rating integer not null check (rating between 1 and 5),
  review_created_at timestamptz not null,
  analysis jsonb default '{}'::jsonb,
  decision text,
  generated_response text,
  response_published boolean default false,
  crm_task_id text,
  recommendation jsonb,
  actions jsonb default '[]'::jsonb,
  created_at timestamptz default now(),
  updated_at timestamptz default now()
);

create index if not exists idx_google_reviews_location_id
  on public.google_reviews (location_id);

create table if not exists public.google_business_connections (
  user_email text primary key,
  google_sub text,
  access_token text not null,
  refresh_token text,
  token_expires_at timestamptz,
  accounts jsonb default '[]'::jsonb,
  locations jsonb default '[]'::jsonb,
  connected_at timestamptz,
  updated_at timestamptz
);
