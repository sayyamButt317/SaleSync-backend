-- Migration 015: Supabase-backed short-term memory for aesthetic agent.
-- Replaces Redis LangGraph checkpointer to avoid Redis Cloud connection limits.

create table if not exists public.agent_thread_state (
    thread_id   text primary key,
    agent       text not null default 'aesthetic',
    state       jsonb not null default '{}'::jsonb,
    updated_at  timestamptz default now()
);

create index if not exists idx_agent_thread_state_updated
    on public.agent_thread_state (updated_at desc);

alter table public.agent_thread_state enable row level security;

drop policy if exists "Allow all on agent_thread_state" on public.agent_thread_state;
create policy "Allow all on agent_thread_state"
    on public.agent_thread_state
    for all
    using (true)
    with check (true);
