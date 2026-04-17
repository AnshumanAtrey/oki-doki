import { createSupabaseServerClient } from "@/lib/supabase/server";
import type { ActivityRow } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function ActivityPage() {
  const sb = await createSupabaseServerClient();
  const since = new Date(Date.now() - 7 * 24 * 60 * 60 * 1000).toISOString();
  const { data } = await sb
    .from("activity")
    .select("*")
    .gte("bucket_hour", since)
    .order("bucket_hour", { ascending: false })
    .limit(200);
  const rows = (data ?? []) as ActivityRow[];

  const byCategory = rows.reduce<Record<string, number>>((acc, r) => {
    const k = r.category ?? "other";
    acc[k] = (acc[k] ?? 0) + (r.duration_s ?? 0);
    return acc;
  }, {});

  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight">Activity (last 7 days)</h1>
      <ul className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-3">
        {Object.entries(byCategory)
          .sort((a, b) => b[1] - a[1])
          .map(([k, v]) => (
            <li key={k} className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
              <div className="text-xs uppercase tracking-wide text-zinc-500">{k}</div>
              <div className="mt-1 text-2xl font-semibold">{(v / 3600).toFixed(1)}h</div>
            </li>
          ))}
        {rows.length === 0 && <li className="text-sm text-zinc-400">No activity captured yet.</li>}
      </ul>
    </div>
  );
}
