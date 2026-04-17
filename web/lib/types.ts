// Shared app types. Regenerate from Supabase with
// `npx supabase gen types typescript --project-id ... > lib/db.ts` when ready.

export type Meal = {
  id: string;
  user_id: string;
  photo_path: string | null;
  calories: number | null;
  sugar_g: number | null;
  items: string[];
  logged_at: string;
};

export type Observation = {
  id: string;
  user_id: string;
  kind: "bruise" | "mood" | "screen_alert" | "posture" | "face_seen" | "other";
  content: string | null;
  metadata: Record<string, unknown>;
  captured_at: string;
};

export type CheckIn = {
  id: string;
  user_id: string;
  prompt: string | null;
  response: string | null;
  mood: string | null;
  created_at: string;
};

export type ActivityRow = {
  id: number;
  user_id: string;
  app_name: string | null;
  window_title: string | null;
  category: string | null;
  duration_s: number | null;
  bucket_hour: string | null;
};
