-- Fix for old code still inserting into public.messages.
-- Also safe if aesthetic_messages is used instead.
-- Run in Supabase SQL Editor.

-- 1) Ensure aesthetic_messages exists (preferred table)
create table if not exists public.aesthetic_messages (
    id                uuid primary key default gen_random_uuid(),
    thread_id         text not null,
    username          text,
    sender            text not null,
    message           text not null,
    agent_paused      boolean default false,
    human_takeover    boolean default false,
    timestamp         timestamptz default now(),
    conversation_mode text default 'DEFAULT'
);

create index if not exists idx_aesthetic_messages_thread_id
    on public.aesthetic_messages (thread_id);

alter table public.aesthetic_messages enable row level security;
drop policy if exists "Allow all on aesthetic_messages" on public.aesthetic_messages;
create policy "Allow all on aesthetic_messages"
    on public.aesthetic_messages for all using (true) with check (true);

-- 2) Add missing columns to legacy public.messages so old deploys stop 500ing
alter table public.messages add column if not exists thread_id text;
alter table public.messages add column if not exists username text;
alter table public.messages add column if not exists sender text;
alter table public.messages add column if not exists agent_paused boolean default false;
alter table public.messages add column if not exists human_takeover boolean default false;
alter table public.messages add column if not exists timestamp timestamptz default now();
alter table public.messages add column if not exists conversation_mode text default 'DEFAULT';

-- message column already exists on public.messages
