-- Migration 003: pgvector embeddings for semantic property search.
-- Optional: if pgvector is not installed on your PostgreSQL server, this
-- migration is skipped and the rest of the app still works (property
-- matching falls back to non-vector filters in code).

DO $migration$
BEGIN
    CREATE EXTENSION IF NOT EXISTS vector;

    ALTER TABLE properties
        ADD COLUMN IF NOT EXISTS embedding vector(1536);

    CREATE INDEX IF NOT EXISTS idx_properties_embedding
        ON properties USING hnsw (embedding vector_cosine_ops);

    CREATE OR REPLACE FUNCTION match_properties(
        query_embedding   vector(1536),
        company_filter    text,
        match_count       int     default 5,
        price_ceiling     numeric default null,
        similarity_threshold float  default 0.25
    )
    RETURNS TABLE (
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
    LANGUAGE plpgsql
    AS $fn$
    BEGIN
        RETURN QUERY
        SELECT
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
            (1 - (p.embedding <=> query_embedding))::float AS similarity
        FROM properties p
        WHERE p.company_name = company_filter
          AND p.embedding    IS NOT NULL
          AND p.status       = 'available'
          AND (price_ceiling IS NULL OR p.price <= price_ceiling)
          AND (1 - (p.embedding <=> query_embedding)) > similarity_threshold
        ORDER BY p.embedding <=> query_embedding
        LIMIT match_count;
    END;
    $fn$;

    RAISE NOTICE 'pgvector migration applied successfully';
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'Skipping pgvector migration (extension not installed): %', SQLERRM;
END;
$migration$;
