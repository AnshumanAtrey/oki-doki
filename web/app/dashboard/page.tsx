import { createSupabaseServerClient } from "@/lib/supabase/server";
import type { Meal, Observation, CheckIn } from "@/lib/types";

export const dynamic = "force-dynamic";

async function loadToday() {
  const sb = await createSupabaseServerClient();
  const since = new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString();
  const [meals, obs, checkins] = await Promise.all([
    sb.from("meals").select("*").gte("logged_at", since).order("logged_at", { ascending: false }).limit(20),
    sb.from("observations").select("*").gte("captured_at", since).order("captured_at", { ascending: false }).limit(20),
    sb.from("checkins").select("*").gte("created_at", since).order("created_at", { ascending: false }).limit(20),
  ]);
  return {
    meals: (meals.data ?? []) as Meal[],
    obs: (obs.data ?? []) as Observation[],
    checkins: (checkins.data ?? []) as CheckIn[],
  };
}

export default async function DashboardHome() {
  const { meals, obs, checkins } = await loadToday();
  const cals = meals.reduce((s, m) => s + (m.calories ?? 0), 0);
  const sugar = meals.reduce((s, m) => s + Number(m.sugar_g ?? 0), 0);

  return (
    <div className="flex flex-col gap-10">
      <section>
        <h1 className="text-2xl font-semibold tracking-tight">Today</h1>
        <p className="mt-1 text-sm text-zinc-500">A gentle view of how they're doing.</p>
      </section>

      <section className="grid grid-cols-3 gap-4">
        <Stat label="Calories" value={cals || "—"} />
        <Stat label="Sugar (g)" value={sugar ? sugar.toFixed(1) : "—"} />
        <Stat label="Check-ins" value={checkins.length || "—"} />
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-zinc-500">Meals</h2>
        <ul className="divide-y divide-zinc-200 dark:divide-zinc-800">
          {meals.length === 0 && <li className="py-3 text-sm text-zinc-400">No meals logged yet today.</li>}
          {meals.map((m) => (
            <li key={m.id} className="flex items-center justify-between py-3 text-sm">
              <span>{m.items.join(", ") || "Meal"}</span>
              <span className="text-zinc-500">
                {m.calories ? `${m.calories} kcal` : ""} {m.sugar_g ? `· ${m.sugar_g}g sugar` : ""}
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-zinc-500">Observations</h2>
        <ul className="divide-y divide-zinc-200 dark:divide-zinc-800">
          {obs.length === 0 && <li className="py-3 text-sm text-zinc-400">Nothing observed in the last 24h.</li>}
          {obs.map((o) => (
            <li key={o.id} className="py-3 text-sm">
              <span className="mr-2 inline-block rounded bg-zinc-100 px-2 py-0.5 text-xs text-zinc-600 dark:bg-zinc-800 dark:text-zinc-300">{o.kind}</span>
              {o.content}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-lg border border-zinc-200 p-4 dark:border-zinc-800">
      <div className="text-xs uppercase tracking-wide text-zinc-500">{label}</div>
      <div className="mt-1 text-2xl font-semibold">{value}</div>
    </div>
  );
}
