-- CampusConnect Sprint 1: richer event metadata, bookmarks, and waitlist.
-- Run this in your Supabase SQL Editor (or via the Supabase CLI).

alter table public.events
  add column if not exists starts_at timestamptz,
  add column if not exists ends_at timestamptz,
  add column if not exists location text,
  add column if not exists description text,
  add column if not exists category text not null default 'Other',
  add column if not exists created_at timestamptz not null default now();

do $$
begin
  if not exists (
    select 1
    from pg_constraint
    where conname = 'events_category_check'
      and conrelid = 'public.events'::regclass
  ) then
    alter table public.events
      add constraint events_category_check
      check (category in ('Workshop', 'Social', 'Sports', 'Music', 'Career', 'Academic', 'Other'));
  end if;
end $$;

create index if not exists idx_events_starts_at on public.events (starts_at);
create index if not exists idx_events_category on public.events (category);

create table if not exists public.saved_events (
  user_id uuid not null references public.users (id) on delete cascade,
  event_id uuid not null references public.events (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (user_id, event_id)
);

create index if not exists idx_saved_events_user_id on public.saved_events (user_id);
alter table public.saved_events enable row level security;

create table if not exists public.waitlist (
  id uuid primary key default gen_random_uuid(),
  event_id uuid not null references public.events (id) on delete cascade,
  user_id uuid not null references public.users (id) on delete cascade,
  created_at timestamptz not null default now(),
  constraint waitlist_event_user_unique unique (event_id, user_id)
);

create index if not exists idx_waitlist_event_created on public.waitlist (event_id, created_at);
create index if not exists idx_waitlist_user_id on public.waitlist (user_id);
alter table public.waitlist enable row level security;
