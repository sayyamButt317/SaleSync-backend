-- Migration 004: replace company_name string linking with company_id UUID
-- Idempotent — safe to run multiple times on a shared DB.

-- 1. properties table
alter table properties
    add column if not exists company_id uuid;

create index if not exists idx_properties_company_id
    on properties (company_id);

-- 2. qualified_leads table
alter table qualified_leads
    add column if not exists company_id uuid;

create index if not exists idx_qleads_company_id
    on qualified_leads (company_id);

-- 3. appointment table
alter table appointment
    add column if not exists company_id uuid;

-- 4. Replace the match_properties RPC to filter by company_id (UUID) instead of company_name.
create or replace function match_properties(
    query_embedding      vector(1536),
    company_id_filter    uuid,
    match_count          int     default 5,
    price_ceiling        numeric default null,
    similarity_threshold float   default 0.25
)
returns table (
    property_id   text,
    company_id    uuid,
    property_type text,
    bedrooms      text,
    area          text,
    location      text,
    price         numeric,
    status        text,
    description   text,
    images        jsonb,
    similarity    float
)
language plpgsql
as $$
begin
    return query
    select
        p.property_id,
        p.company_id,
        p.property_type,
        p.bedrooms,
        p.area,
        p.location,
        p.price,
        p.status,
        p.description,
        p.images,
        (1 - (p.embedding <=> query_embedding))::float as similarity
    from properties p
    where p.company_id  = company_id_filter
      and p.embedding   is not null
      and p.status      = 'available'
      and (price_ceiling is null or p.price <= price_ceiling)
      and (1 - (p.embedding <=> query_embedding)) > similarity_threshold
    order by p.embedding <=> query_embedding
    limit match_count;
end;
$$;
