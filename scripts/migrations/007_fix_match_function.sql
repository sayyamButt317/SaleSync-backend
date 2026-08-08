-- Migration 007: drop the old text-based match_properties function (from 003)
-- and replace with a cleaner version using company_id uuid + no hard threshold
-- (ordering by similarity + LIMIT is enough; a low floor just removes noise).

-- Drop the old overload that takes company_filter text (from migration 003).
drop function if exists match_properties(vector, text, int, numeric, float);

-- Replace the uuid-based function with an improved version:
--   * similarity_threshold defaults to 0.1 (was 0.25, too strict)
--   * if fewer than match_count rows pass the threshold, still return what we have
create or replace function match_properties(
    query_embedding      vector(1536),
    company_id_filter    uuid,
    match_count          int     default 5,
    price_ceiling        numeric default null,
    similarity_threshold float   default 0.60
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
    where p.company_id = company_id_filter
      and p.embedding  is not null
      and p.status     = 'available'
      and (price_ceiling is null or p.price <= price_ceiling)
      and (1 - (p.embedding <=> query_embedding)) > similarity_threshold
    order by p.embedding <=> query_embedding
    limit match_count;
end;
$$;
