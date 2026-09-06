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

-- 3. appointment table (column may already exist from 000)
alter table appointment
    add column if not exists company_id uuid;

-- 4. Replace match_properties when pgvector is available.
DO $migration$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_type WHERE typname = 'vector') THEN
        EXECUTE $fn$
        CREATE OR REPLACE FUNCTION match_properties(
            query_embedding      vector(1536),
            company_id_filter    uuid,
            match_count          int     default 5,
            price_ceiling        numeric default null,
            similarity_threshold float   default 0.25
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
            WHERE p.company_id  = company_id_filter
              AND p.embedding   IS NOT NULL
              AND p.status      = 'available'
              AND (price_ceiling IS NULL OR p.price <= price_ceiling)
              AND (1 - (p.embedding <=> query_embedding)) > similarity_threshold
            ORDER BY p.embedding <=> query_embedding
            LIMIT match_count;
        END;
        $body$;
        $fn$;
    END IF;
END;
$migration$;
