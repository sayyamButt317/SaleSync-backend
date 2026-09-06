-- Migration 007: drop the old text-based match_properties function (from 003)
-- and replace with a cleaner version using company_id uuid.
-- Skipped automatically when pgvector is not installed.

DO $migration$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'vector') THEN
        RAISE NOTICE 'Skipping match_properties update (pgvector not installed)';
        RETURN;
    END IF;

    EXECUTE 'DROP FUNCTION IF EXISTS match_properties(vector, text, int, numeric, float)';

    EXECUTE $fn$
    CREATE OR REPLACE FUNCTION match_properties(
        query_embedding      vector(1536),
        company_id_filter    uuid,
        match_count          int     default 5,
        price_ceiling        numeric default null,
        similarity_threshold float   default 0.60
    )
    RETURNS TABLE (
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
    LANGUAGE plpgsql
    AS $body$
    BEGIN
        RETURN QUERY
        SELECT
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
            (1 - (p.embedding <=> query_embedding))::float AS similarity
        FROM properties p
        WHERE p.company_id = company_id_filter
          AND p.embedding  IS NOT NULL
          AND p.status     = 'available'
          AND (price_ceiling IS NULL OR p.price <= price_ceiling)
          AND (1 - (p.embedding <=> query_embedding)) > similarity_threshold
        ORDER BY p.embedding <=> query_embedding
        LIMIT match_count;
    END;
    $body$;
    $fn$;
END;
$migration$;
