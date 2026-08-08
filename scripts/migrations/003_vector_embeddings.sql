-- Migration 003: pgvector embeddings for semantic property search
-- Idempotent — safe to run multiple times on a shared DB.

-- 1. Enable the pgvector extension (requires Supabase Pro or self-hosted with the extension).
create extension if not exists vector;

-- 2. Add the embedding column to the properties table.
--    text-embedding-3-small produces 1536-dimensional vectors.
alter table properties
    add column if not exists embedding vector(1536);

-- 3. HNSW index for fast approximate cosine similarity search.
--    Works well from day one even with a small number of rows.
create index if not exists idx_properties_embedding
    on properties using hnsw (embedding vector_cosine_ops);

-- 4. RPC function called by the Python matcher.
--    Accepts the buyer's query embedding + optional hard price ceiling.
--    Returns rows ordered by cosine similarity (most similar first).
create or replace function match_properties(
    query_embedding   vector(1536),
    company_filter    text,
    match_count       int     default 5,
    price_ceiling     numeric default null,
    similarity_threshold float  default 0.25
)
returns table (
    property_id   text,
    company_name  text,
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
        p.company_name,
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
    where p.company_name = company_filter
      and p.embedding    is not null
      and p.status       = 'available'
      and (price_ceiling is null or p.price <= price_ceiling)
      and (1 - (p.embedding <=> query_embedding)) > similarity_threshold
    order by p.embedding <=> query_embedding
    limit match_count;
end;
$$;
