-- Migration 014: per-thread human handoff / agent pause control.

create table if not exists public.conversation_control (
    thread_id         text primary key,
    agent_paused      boolean not null default false,
    human_takeover    boolean not null default false,
    conversation_mode text not null default 'DEFAULT',
    updated_by        text,
    updated_at        timestamptz default now()
);

create index if not exists idx_conversation_control_paused
    on public.conversation_control (agent_paused);

alter table public.conversation_control enable row level security;

drop policy if exists "Allow all on conversation_control" on public.conversation_control;
create policy "Allow all on conversation_control"
    on public.conversation_control
    for all
    using (true)
    with check (true);
