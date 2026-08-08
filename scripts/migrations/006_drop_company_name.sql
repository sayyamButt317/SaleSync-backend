-- Migration 006: drop company_name from tables now fully migrated to company_id.
alter table properties      drop column if exists company_name;
alter table qualified_leads drop column if exists company_name;
