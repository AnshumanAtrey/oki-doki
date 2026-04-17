import Link from "next/link";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex flex-col w-full min-h-full">
      <header className="border-b border-zinc-200 dark:border-zinc-800">
        <nav className="mx-auto max-w-5xl flex items-center justify-between px-6 py-4">
          <Link href="/dashboard" className="font-semibold tracking-tight">
            companion · parent view
          </Link>
          <ul className="flex gap-6 text-sm text-zinc-500 dark:text-zinc-400">
            <li><Link href="/dashboard">Today</Link></li>
            <li><Link href="/dashboard/meals">Meals</Link></li>
            <li><Link href="/dashboard/activity">Activity</Link></li>
            <li><Link href="/dashboard/checkins">Check-ins</Link></li>
          </ul>
        </nav>
      </header>
      <main className="mx-auto w-full max-w-5xl flex-1 px-6 py-8">{children}</main>
    </div>
  );
}
