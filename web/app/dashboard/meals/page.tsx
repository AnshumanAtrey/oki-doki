import { createSupabaseServerClient } from "@/lib/supabase/server";
import type { Meal } from "@/lib/types";

export const dynamic = "force-dynamic";

export default async function MealsPage() {
  const sb = await createSupabaseServerClient();
  const { data } = await sb.from("meals").select("*").order("logged_at", { ascending: false }).limit(50);
  const meals = (data ?? []) as Meal[];
  return (
    <div>
      <h1 className="text-2xl font-semibold tracking-tight">Meals</h1>
      <ul className="mt-6 divide-y divide-zinc-200 dark:divide-zinc-800">
        {meals.length === 0 && <li className="py-3 text-sm text-zinc-400">No meals yet.</li>}
        {meals.map((m) => (
          <li key={m.id} className="flex items-center justify-between py-3 text-sm">
            <div>
              <div>{m.items.join(", ") || "Meal"}</div>
              <div className="text-xs text-zinc-500">{new Date(m.logged_at).toLocaleString()}</div>
            </div>
            <div className="text-right text-zinc-500">
              {m.calories ? `${m.calories} kcal` : "—"}
              {m.sugar_g ? <div className="text-xs">{m.sugar_g}g sugar</div> : null}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
