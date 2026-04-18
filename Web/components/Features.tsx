"use client";

import { MessageCircle, ScanFace, Activity, MoonStar, ShieldCheck } from "lucide-react";
import RadialOrbitalTimeline from "@/components/ui/radial-orbital-timeline";

const timelineData = [
  {
    id: 1,
    title: "Morning Ritual",
    date: "90 Seconds",
    content: "Oki-Doki blinks awake and interacts with them by name. 'Did you sleep well? What's for breakfast?' Just a simple, gentle conversation to start the day.",
    category: "Connection",
    icon: MessageCircle,
    relatedIds: [2, 3],
    status: "completed" as const,
    energy: 100,
  },
  {
    id: 2,
    title: "Food Scan",
    date: "Meal Time",
    content: "They hold up the plate. Oki-Doki sees it, lists the meal, and quietly tracks nutrition. No forms, no apps.",
    category: "Health",
    icon: ScanFace,
    relatedIds: [1, 4],
    status: "completed" as const,
    energy: 85,
  },
  {
    id: 3,
    title: "Health Moments",
    date: "As Needed",
    content: "'My knee hurts' or 'Here are my tests'. Oki-Doki remembers, explains tests in plain language, and checks in later.",
    category: "Care",
    icon: Activity,
    relatedIds: [1, 5],
    status: "in-progress" as const,
    energy: 70,
  },
  {
    id: 4,
    title: "Evening Wind Down",
    date: "Daily",
    content: "'How was your day? What was the best part?' Oki-Doki listens, records the mood, and remembers for tomorrow.",
    category: "Mental Wellbeing",
    icon: MoonStar,
    relatedIds: [2, 5],
    status: "pending" as const,
    energy: 40,
  },
  {
    id: 5,
    title: "Gifter Alert",
    date: "Passive",
    content: "You get a beautiful daily summary card and gentle trend alerts. You know they are okay, without surveillance.",
    category: "Peace of Mind",
    icon: ShieldCheck,
    relatedIds: [3, 4],
    status: "pending" as const,
    energy: 90,
  },
];

export default function Features() {
  return (
    <section id="features" className="w-full bg-transparent pt-8 pb-20 sm:pt-12 relative overflow-hidden">
      {/* Background glow */}
      <div className="absolute top-1/2 left-1/2 -translate-x-1/2 -translate-y-1/2 w-[800px] h-[800px] bg-blue-300/20 rounded-full blur-[120px] pointer-events-none" />

      <div className="container mx-auto px-4 md:px-6 relative z-10 flex flex-col items-center text-center">
        <div className="inline-flex items-center rounded-full border border-blue-500/30 bg-blue-500/10 px-3 py-1 text-sm text-blue-300 font-medium mb-6 backdrop-blur-sm">
          A Gentle Companion
        </div>
        <h2 className="text-3xl md:text-5xl font-bold text-slate-900 tracking-tight mb-6 max-w-2xl">
          Care without the nag.
        </h2>
        <p className="text-lg text-slate-600 max-w-xl mx-auto mb-10">
          Health apps fail because they require work. Oki-Doki is just... there. A simple desk companion that notices the little things. Let&apos;s see how:
        </p>
      </div>

      <div className="w-full relative h-[600px] mt-0">
         <RadialOrbitalTimeline timelineData={timelineData} />
      </div>
    </section>
  );
}
