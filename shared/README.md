# Shared — Supabase schema

Run `schema.sql` in the SQL editor of a fresh Supabase project, then `rls.sql`.
Add a **private** storage bucket named `photos` and apply the policies noted at
the bottom of `rls.sql`.

The same table names are mirrored on the Mac in `agent/…/storage/sqlite.py`
(minus RLS, plus a `synced` flag) so the local DB is a 1:1 buffer for the cloud.
