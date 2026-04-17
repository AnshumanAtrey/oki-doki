import { createSupabaseServerClient } from "@/lib/supabase/server";
import type { CheckIn } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function CheckinsPage() {
  const sb = await createSupabaseServerClient();
  const { data } = await sb.from("checkins").select("*").order("created_at", { ascending: false }).limit(50);
  const list = (data ?? []) as CheckIn[];
  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight">Check-ins</h1>
      <ul className="mt-6 divide-y divide-zinc-200 dark:divide-zinc-800">
        {list.length === 0 && <li className="py-3 text-sm text-zinc-400">No check-ins yet.</li>}
        {list.map((c) => (
          <li key={c.id} className="py-3 text-sm">
            <div className="text-xs text-zinc-500">{new Date(c.created_at).toLocaleString()}</div>
            {c.prompt && <div className="mt-1 text-zinc-400">🐼 {c.prompt}</div>}
            {c.response && <div className="mt-1">{c.response}</div>}
            {c.mood && <div className="mt-1 text-xs text-zinc-500">mood · {c.mood}</div>}
          </li>
        ))}
      </ul>
    </div>
  );
}
