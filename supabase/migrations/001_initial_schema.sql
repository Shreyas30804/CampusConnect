-- CampusConnect initial schema and atomic registration helper.
-- Run this in your Supabase SQL Editor (or via the Supabase CLI).

create table if not exists public.users (
  id uuid primary key default gen_random_uuid(),
  email text not null unique,
  role text not null default 'attendee' check (role in ('attendee', 'organizer')),
  created_at timestamptz not null default now()
);

create table if not exists public.events (
  id uuid primary key default gen_random_uuid(),
  organizer_id uuid not null references public.users (id) on delete cascade,
  title text not null check (char_length(trim(title)) >= 3),
  capacity integer not null check (capacity between 1 and 10000),
  status text not null default 'open' check (status in ('open', 'closed', 'cancelled')),
  created_at timestamptz not null default now()
);

create table if not exists public.registrations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references public.users (id) on delete cascade,
  event_id uuid not null references public.events (id) on delete cascade,
  created_at timestamptz not null default now(),
  constraint registrations_event_user_unique unique (event_id, user_id)
);

create index if not exists idx_events_organizer_id on public.events (organizer_id);
create index if not exists idx_registrations_event_id on public.registrations (event_id);
create index if not exists idx_registrations_user_id on public.registrations (user_id);

-- Atomic registration function that locks the event row to prevent overbooking
-- under concurrent requests.
create or replace function public.register_for_event(
  p_event_id uuid,
  p_user_id uuid
)
returns public.registrations
language plpgsql
security definer
set search_path = public
as $$
declare
  v_event public.events%rowtype;
  v_count integer;
  v_registration public.registrations%rowtype;
begin
  select * into v_event
  from public.events
  where id = p_event_id
  for update;

  if not found then
    raise exception 'Event not found.' using errcode = 'P0002';
  end if;

  if v_event.status <> 'open' then
    raise exception 'Registration is closed for this event.' using errcode = 'P0001';
  end if;

  if exists (
    select 1
    from public.registrations
    where event_id = p_event_id and user_id = p_user_id
  ) then
    raise exception 'You are already registered for this event.' using errcode = '23505';
  end if;

  select count(*) into v_count
  from public.registrations
  where event_id = p_event_id;

  if v_event.capacity > 0 and v_count >= v_event.capacity then
    raise exception 'This event is full.' using errcode = 'P0003';
  end if;

  insert into public.registrations (event_id, user_id)
  values (p_event_id, p_user_id)
  returning * into v_registration;

  return v_registration;
end;
$$;

revoke execute on function public.register_for_event(uuid, uuid) from public, anon, authenticated;
grant execute on function public.register_for_event(uuid, uuid) to service_role;
