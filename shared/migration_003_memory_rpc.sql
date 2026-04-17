-- Migration 003 · RPC for semantic memory retrieval (pgvector cosine) +
-- permanent-memory lookup used in every LLM context build.
-- Idempotent — safe to re-run (CREATE OR REPLACE).

-- Semantic similarity search. Only considers memories that have an embedding.
-- Returns top-K ordered by cosine distance ascending (closest = most relevant).
create or replace function public.match_memories(
    _user_id uuid,
    _query_vec vector(1536),
    _k int default 5
)
returns table (
    id         uuid,
    content    text,
    tags       text[],
    memory_type text,
    importance  text,
    similarity  float,
    created_at  timestamptz
)
language sql
stable
as $$
    select m.id, m.content, m.tags, m.memory_type, m.importance,
           1 - (m.embedding <=> _query_vec) as similarity,
           m.created_at
    from public.memories m
    where m.user_id = _user_id
      and m.embedding is not null
    order by m.embedding <=> _query_vec
    limit _k
$$;

-- Permanent memories — always included in LLM context regardless of query
-- relevance. These are the "who the user is forever" facts.
create or replace function public.get_permanent_memories(
    _user_id uuid
)
returns table (
    id         uuid,
    content    text,
    memory_type text,
    created_at  timestamptz
)
language sql
stable
as $$
    select m.id, m.content, m.memory_type, m.created_at
    from public.memories m
    where m.user_id = _user_id
      and m.importance = 'permanent'
      and (m.valid_until is null or m.valid_until > now())
    order by m.created_at desc
$$;
