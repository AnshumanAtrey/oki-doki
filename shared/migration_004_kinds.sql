-- Expand observation kinds to match what the agent actually emits.
-- Idempotent.
alter table public.observations
    drop constraint if exists observations_kind_check;
alter table public.observations
    add constraint observations_kind_check
    check (kind in (
        'bruise', 'mood', 'screen_alert', 'posture', 'face_seen',
        'medical_report', 'emergency', 'symptom', 'sleep', 'medication', 'other'
    ));
