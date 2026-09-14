-- Migration 016: Instagram e-commerce catalog, customers, orders, messages.
-- Used by the Instagram Sales Agent (fashion / clothing MVP).

-- Connections: map Instagram business account → company
create table if not exists public.instagram_connections (
    id                      uuid primary key default gen_random_uuid(),
    company_id              uuid,
    company_name            text,
    ig_business_account_id  text not null unique,
    page_id                 text,
    access_token            text,
    is_active               boolean default true,
    created_at              timestamptz default now(),
    updated_at              timestamptz default now()
);

create index if not exists idx_ig_connections_company
    on public.instagram_connections (company_id);

-- Customers (Instagram shoppers)
create table if not exists public.ig_customers (
    id                  uuid primary key default gen_random_uuid(),
    company_id          text not null,
    instagram_user_id   text not null,
    username            text,
    name                text,
    phone               text,
    email               text,
    city                text,
    preferences         jsonb default '{}'::jsonb,
    lead_status         text default 'new_lead',
    last_product_id     text,
    last_conversation_at timestamptz,
    created_at          timestamptz default now(),
    updated_at          timestamptz default now(),
    unique (company_id, instagram_user_id)
);

create index if not exists idx_ig_customers_company
    on public.ig_customers (company_id);

-- Products
create table if not exists public.ig_products (
    id              uuid primary key default gen_random_uuid(),
    company_id      text not null,
    name            text not null,
    description     text,
    category        text,
    price           numeric(12, 2) not null,
    sale_price      numeric(12, 2),
    currency        text default 'PKR',
    status          text default 'active',
    sku             text,
    brand           text,
    material        text,
    tags            text[] default '{}',
    colors          text[] default '{}',
    sizes           text[] default '{}',
    images          text[] default '{}',
    product_url     text,
    occasion        text,
    style           text,
    gender          text,
    created_at      timestamptz default now(),
    updated_at      timestamptz default now()
);

create index if not exists idx_ig_products_company
    on public.ig_products (company_id);
create index if not exists idx_ig_products_category
    on public.ig_products (lower(category));
create index if not exists idx_ig_products_name
    on public.ig_products (lower(name));

-- Variants (size / color stock)
create table if not exists public.ig_product_variants (
    id              uuid primary key default gen_random_uuid(),
    company_id      text not null,
    product_id      uuid not null references public.ig_products(id) on delete cascade,
    size            text,
    color           text,
    sku             text,
    stock_quantity  integer not null default 0,
    status          text default 'active',
    created_at      timestamptz default now(),
    updated_at      timestamptz default now()
);

create index if not exists idx_ig_variants_product
    on public.ig_product_variants (product_id);
create index if not exists idx_ig_variants_company
    on public.ig_product_variants (company_id);

-- Orders
create table if not exists public.ig_orders (
    id                  uuid primary key default gen_random_uuid(),
    company_id          text not null,
    customer_id         uuid references public.ig_customers(id),
    thread_id           text,
    status              text default 'pending',
    total_amount        numeric(12, 2),
    currency            text default 'PKR',
    payment_method      text,
    shipping_name       text,
    shipping_phone      text,
    shipping_city       text,
    shipping_address    text,
    notes               text,
    created_at          timestamptz default now(),
    updated_at          timestamptz default now()
);

create index if not exists idx_ig_orders_company
    on public.ig_orders (company_id);
create index if not exists idx_ig_orders_customer
    on public.ig_orders (customer_id);

create table if not exists public.ig_order_items (
    id              uuid primary key default gen_random_uuid(),
    order_id        uuid not null references public.ig_orders(id) on delete cascade,
    company_id      text not null,
    product_id      uuid,
    variant_id      uuid,
    product_name    text,
    size            text,
    color           text,
    quantity        integer not null default 1,
    unit_price      numeric(12, 2),
    created_at      timestamptz default now()
);

-- Conversation messages
create table if not exists public.ig_messages (
    id                  uuid primary key default gen_random_uuid(),
    company_id          text not null,
    thread_id           text not null,
    instagram_user_id   text,
    sender              text not null,
    message             text,
    intent              text,
    human_handoff       boolean default false,
    agent_paused        boolean default false,
    metadata            jsonb default '{}'::jsonb,
    created_at          timestamptz default now()
);

create index if not exists idx_ig_messages_thread
    on public.ig_messages (thread_id, created_at);

-- Agent config per company
create table if not exists public.ig_agent_configs (
    company_id              text primary key,
    agent_name              text default 'Sales Assistant',
    tone                    text default 'friendly',
    currency                text default 'PKR',
    order_enabled           boolean default true,
    recommendations_enabled boolean default true,
    followups_enabled       boolean default false,
    human_handoff_enabled   boolean default true,
    cod_enabled             boolean default true,
    greeting                text,
    working_hours           text,
    created_at              timestamptz default now(),
    updated_at              timestamptz default now()
);

-- Conversation control (AI / human mode)
create table if not exists public.ig_conversation_control (
    thread_id           text primary key,
    company_id          text,
    agent_paused        boolean default false,
    human_takeover      boolean default false,
    conversation_mode   text default 'AI',
    updated_by          text,
    updated_at          timestamptz default now()
);

-- RLS (service role bypasses; keep open for backend service key)
alter table public.instagram_connections enable row level security;
alter table public.ig_customers enable row level security;
alter table public.ig_products enable row level security;
alter table public.ig_product_variants enable row level security;
alter table public.ig_orders enable row level security;
alter table public.ig_order_items enable row level security;
alter table public.ig_messages enable row level security;
alter table public.ig_agent_configs enable row level security;
alter table public.ig_conversation_control enable row level security;

do $$
declare
    t text;
begin
    foreach t in array array[
        'instagram_connections',
        'ig_customers',
        'ig_products',
        'ig_product_variants',
        'ig_orders',
        'ig_order_items',
        'ig_messages',
        'ig_agent_configs',
        'ig_conversation_control'
    ]
    loop
        execute format(
            'drop policy if exists "Allow all on %1$s" on public.%1$s;
             create policy "Allow all on %1$s" on public.%1$s for all using (true) with check (true);',
            t
        );
    end loop;
end $$;
