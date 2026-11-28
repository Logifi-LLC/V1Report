-- Pilot score voting (reader sentiment). Service-role access only; no public RLS policies.
-- Apply in the Supabase SQL editor or via CLI against the V1 Report project.
-- Required Vercel env: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY

create table if not exists public.pilot_scores (
  gauge text not null check (gauge in ('majors', 'regionals')),
  month_key text not null,
  official_score numeric(5, 1) not null,
  pilot_score numeric(5, 1) not null,
  higher_votes integer not null default 0 check (higher_votes >= 0),
  lower_votes integer not null default 0 check (lower_votes >= 0),
  updated_at timestamptz not null default now(),
  primary key (gauge, month_key)
);

comment on table public.pilot_scores is
  'Current-month reader pilot scores. Resets to the official score at month start.';

create table if not exists public.pilot_votes (
  id bigint generated always as identity primary key,
  gauge text not null check (gauge in ('majors', 'regionals')),
  ip_hash text not null,
  week_key text not null,
  created_at timestamptz not null default now(),
  unique (gauge, ip_hash, week_key)
);

comment on table public.pilot_votes is
  'One hashed-IP vote per gauge per ISO week (server-side anti-spam).';

create table if not exists public.pilot_score_history (
  gauge text not null check (gauge in ('majors', 'regionals')),
  month_key text not null,
  official_score numeric(5, 1) not null,
  final_pilot_score numeric(5, 1) not null,
  higher_votes integer not null default 0,
  lower_votes integer not null default 0,
  snapped_at timestamptz not null default now(),
  primary key (gauge, month_key)
);

comment on table public.pilot_score_history is
  'Month-end snapshots of final pilot scores for possible future metric use. Not blended into the official score.';

create index if not exists pilot_votes_week_idx
  on public.pilot_votes (week_key);

alter table public.pilot_scores enable row level security;
alter table public.pilot_votes enable row level security;
alter table public.pilot_score_history enable row level security;

-- No policies: anon/authenticated cannot read or write. Service role bypasses RLS.
