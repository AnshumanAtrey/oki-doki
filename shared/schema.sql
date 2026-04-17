-- Supabase schema for the desktop companion.
-- Run in the SQL editor of a fresh Supabase project.

create extension if not exists vector;
create extension if not exists "pgcrypto";

-- ---------- users & pairings ----------
create table if not exists public.users (
    id          uuid primary key default auth.uid(),
    email       text unique,
    role        text not null default 'loved_one' check (role in ('parent','loved_one')),
    animal      text default 'panda',
    display_name text,
    created_at  timestamptz not null default now()
);

create table if not exists public.pairings (
    parent_id    uuid not null references public.users(id) on delete cascade,
    loved_one_id uuid not null references public.users(id) on delete cascade,
    permissions  jsonb not null default '{"meals":true,"activity":true,"photos":true,"checkins":true}',
    accepted_at  timestamptz,
    created_at   timestamptz not null default now(),
    primary key (parent_id, loved_one_id)
);

-- ---------- devices ----------
create table if not exists public.devices (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null references public.users(id) on delete cascade,
    animal      text,
    serial      text,
    voice_preset text,
    paired_at   timestamptz default now()
);

-- ---------- behavioural data ----------
create table if not exists public.meals (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null references public.users(id) on delete cascade,
    photo_path  text,
    calories    int,
    sugar_g     numeric(6,2),
    items       jsonb default '[]',
    logged_at   timestamptz not null default now()
);
create index if not exists ix_meals_user_day on public.meals(user_id, logged_at desc);

create table if not exists public.observations (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null references public.users(id) on delete cascade,
    kind        text not null check (kind in ('bruise','mood','screen_alert','posture','face_seen','other')),
    content     text,
    metadata    jsonb default '{}',
    captured_at timestamptz not null default now()
);
create index if not exists ix_obs_user_day on public.observations(user_id, captured_at desc);

create table if not exists public.checkins (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null references public.users(id) on delete cascade,
    prompt      text,
    response    text,
    mood        text,
    created_at  timestamptz not null default now()
);

create table if not exists public.activity (
    id          bigserial primary key,
    user_id     uuid not null references public.users(id) on delete cascade,
    app_name    text,
    window_title text,
    category    text,
    duration_s  int,
    bucket_hour timestamptz
);
create index if not exists ix_activity_user_hour on public.activity(user_id, bucket_hour desc);

-- ---------- chat & memory ----------
create table if not exists public.messages (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null references public.users(id) on delete cascade,
    role        text not null check (role in ('user','assistant')),
    content     text not null,
    modality    text default 'text',
    created_at  timestamptz not null default now()
);
create index if not exists ix_messages_user_time on public.messages(user_id, created_at desc);

create table if not exists public.memories (
    id          uuid primary key default gen_random_uuid(),
    user_id     uuid not null references public.users(id) on delete cascade,
    content     text not null,
    tags        text[] default '{}',
    embedding   vector(1536),
    created_at  timestamptz not null default now()
);
create index if not exists ix_memories_user on public.memories(user_id, created_at desc);
create index if not exists ix_memories_vec on public.memories using ivfflat (embedding vector_cosine_ops);

-- ---------- storage bucket hint ----------
-- In the Supabase dashboard create a private bucket "photos" with path scheme
-- {user_id}/{uuid}.jpg. RLS policies for the bucket are in rls.sql.
