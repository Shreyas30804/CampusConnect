-- CampusConnect event announcements (organizer-to-participants chatbox).
-- Run this in your Supabase SQL Editor (or via the Supabase CLI).

create table if not exists public.announcements (
  id uuid primary key default gen_random_uuid(),
  event_id uuid not null references public.events (id) on delete cascade,
  author_id uuid not null references public.users (id) on delete cascade,
  message text not null check (char_length(trim(message)) between 1 and 1000),
  created_at timestamptz not null default now()
);

create index if not exists idx_announcements_event_created
  on public.announcements (event_id, created_at);

create index if not exists idx_announcements_author_id
  on public.announcements (author_id);

-- Keep RLS enabled; the Flask backend uses service_role to enforce
-- organizer-only posting and participant-only reading.
alter table public.announcements enable row level security;
