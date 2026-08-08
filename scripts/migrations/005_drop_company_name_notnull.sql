-- Migration 005: make company_name nullable now that company_id is the tenant key.
alter table properties     alter column company_name drop not null;
alter table qualified_leads alter column company_name drop not null;
