begin;

create table public.profiles (
  id uuid primary key references auth.users(id) on delete cascade,
  full_name text not null default '' check (char_length(full_name) <= 120),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create table public.training_consents (
  user_id uuid primary key references auth.users(id) on delete cascade,
  granted boolean not null default false,
  updated_at timestamptz not null default now()
);

create function public.user_service_touch_updated_at()
returns trigger language plpgsql set search_path = '' as $$
begin
  new.updated_at = now();
  return new;
end;
$$;
revoke all on function public.user_service_touch_updated_at() from public;
create trigger profiles_updated_at before update on public.profiles
for each row execute function public.user_service_touch_updated_at();
create trigger training_consents_updated_at before update on public.training_consents
for each row execute function public.user_service_touch_updated_at();

alter table public.profiles enable row level security;
alter table public.training_consents enable row level security;
revoke all on public.profiles, public.training_consents from public, anon, authenticated;
grant select, insert, update on public.profiles, public.training_consents to authenticated;

create policy profiles_select on public.profiles for select to authenticated
using ((select auth.uid()) = id);
create policy profiles_insert on public.profiles for insert to authenticated
with check ((select auth.uid()) = id);
create policy profiles_update on public.profiles for update to authenticated
using ((select auth.uid()) = id) with check ((select auth.uid()) = id);
create policy consent_select on public.training_consents for select to authenticated
using ((select auth.uid()) = user_id);
create policy consent_insert on public.training_consents for insert to authenticated
with check ((select auth.uid()) = user_id);
create policy consent_update on public.training_consents for update to authenticated
using ((select auth.uid()) = user_id) with check ((select auth.uid()) = user_id);

commit;
