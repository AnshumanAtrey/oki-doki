-- Migration 002 · Health-profile + typed memories + observation severity.
-- Idempotent — safe to re-run.

-- --- memories: typing + lifecycle ---
alter table public.memories
    add column if not exists memory_type text
        check (memory_type in ('profile','condition','medication','preference','event','observation','cycle','other'))
        default 'other';
alter table public.memories
    add column if not exists importance text
        check (importance in ('permanent','recurring','episodic'))
        default 'episodic';
alter table public.memories add column if not exists valid_from  timestamptz;
alter table public.memories add column if not exists valid_until timestamptz;

create index if not exists ix_memories_user_type
    on public.memories(user_id, memory_type, importance, created_at desc);

-- --- users: structured profile ---
alter table public.users
    add column if not exists profile jsonb not null default '{}'::jsonb;

-- --- observations: severity for the gifter "attention needed" feed ---
alter table public.observations
    add column if not exists severity text
        check (severity in ('info','low','medium','high','urgent'))
        default 'info';
alter table public.observations
    add column if not exists title text;
alter table public.observations
    add column if not exists metadata_photo_path text;

create index if not exists ix_obs_user_severity
    on public.observations(user_id, severity, captured_at desc);
