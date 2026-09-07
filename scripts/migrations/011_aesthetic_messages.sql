-- Aesthetic WhatsApp conversation messages.
-- Run in Supabase SQL Editor (existing public.messages has a different schema).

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
    on public.aesthetic_messages
    for all
    using (true)
    with check (true);
