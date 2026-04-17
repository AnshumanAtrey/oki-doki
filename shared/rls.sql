-- Row-level security for the companion schema.
-- Model:
--   • A user (loved_one) can see/write their own rows.
--   • A parent paired with them can READ their data (accepted pairings only).
--   • Only the loved_one can WRITE their own rows. Parents are read-only.

alter table public.users        enable row level security;
alter table public.pairings     enable row level security;
alter table public.devices      enable row level security;
alter table public.meals        enable row level security;
alter table public.observations enable row level security;
alter table public.checkins     enable row level security;
alter table public.activity     enable row level security;
alter table public.messages     enable row level security;
alter table public.memories     enable row level security;

-- helper: is auth.uid() paired parent of user_id?
create or replace function public.is_paired_parent(_uid uuid)
returns boolean language sql stable as $$
    select exists (
        select 1 from public.pairings
        where parent_id = auth.uid()
          and loved_one_id = _uid
          and accepted_at is not null
    );
$$;

-- users: readable by self + paired parent
drop policy if exists users_select on public.users;
create policy users_select on public.users for select
    using (id = auth.uid() or public.is_paired_parent(id));

drop policy if exists users_update_self on public.users;
create policy users_update_self on public.users for update
    using (id = auth.uid()) with check (id = auth.uid());

-- pairings: visible to both sides
drop policy if exists pairings_select on public.pairings;
create policy pairings_select on public.pairings for select
    using (parent_id = auth.uid() or loved_one_id = auth.uid());

drop policy if exists pairings_insert on public.pairings;
create policy pairings_insert on public.pairings for insert
    with check (parent_id = auth.uid() or loved_one_id = auth.uid());

drop policy if exists pairings_update on public.pairings;
create policy pairings_update on public.pairings for update
    using (loved_one_id = auth.uid()) with check (loved_one_id = auth.uid());

-- generic per-user tables
do $$
declare t text;
begin
  foreach t in array array['devices','meals','observations','checkins','activity','messages','memories'] loop
    execute format('drop policy if exists %I_select on public.%I', t, t);
    execute format('create policy %I_select on public.%I for select
                      using (user_id = auth.uid() or public.is_paired_parent(user_id))', t, t);

    execute format('drop policy if exists %I_write on public.%I', t, t);
    execute format('create policy %I_write on public.%I for all
                      using  (user_id = auth.uid())
                      with check (user_id = auth.uid())', t, t);
  end loop;
end$$;

-- storage.objects policies for the "photos" bucket: path is {user_id}/{uuid}.jpg
-- Apply these in the Supabase dashboard (Storage → photos → Policies):
--   select: (bucket_id = 'photos') and (
--              (storage.foldername(name))[1] = auth.uid()::text
--           or public.is_paired_parent(((storage.foldername(name))[1])::uuid))
--   insert/update/delete: (bucket_id = 'photos')
--              and (storage.foldername(name))[1] = auth.uid()::text
