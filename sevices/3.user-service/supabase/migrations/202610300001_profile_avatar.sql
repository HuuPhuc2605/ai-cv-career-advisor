begin;
alter table public.profiles add column if not exists avatar_data text not null default '';
alter table public.profiles drop constraint if exists profiles_avatar_data_length;
alter table public.profiles add constraint profiles_avatar_data_length check (char_length(avatar_data) <= 33000);
notify pgrst, 'reload schema';
commit;
