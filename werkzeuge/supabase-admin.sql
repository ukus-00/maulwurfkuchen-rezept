-- Admin-Bereich: Nur DEIN Konto darf Bewertungen (mit Kommentaren) lesen und löschen.
-- Voraussetzung: Du hast in Supabase unter Authentication -> Users deinen Benutzer angelegt.
-- In Supabase: links "SQL Editor" öffnen, alles hier einfügen,
-- in Schritt 4 deine E-Mail-Adresse eintragen und auf "Run" klicken.

-- 1. Liste der Admins. Hier steht nur die Benutzer-ID, kein Passwort.
create table if not exists public.admins (
  user_id uuid primary key references auth.users (id) on delete cascade
);
alter table public.admins enable row level security;
-- Keine Regel für admins = von außen kann niemand diese Liste lesen oder ändern.

-- 2. Hilfsfunktion: Ist die angemeldete Person ein Admin?
create or replace function public.ist_admin()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (select 1 from public.admins where user_id = auth.uid());
$$;
revoke all on function public.ist_admin() from public;
grant execute on function public.ist_admin() to authenticated;

-- 3. Regeln für die Bewertungen: Nur Admins dürfen lesen und löschen.
drop policy if exists "Admins duerfen lesen" on public.bewertungen;
create policy "Admins duerfen lesen"
  on public.bewertungen for select
  to authenticated
  using ((select public.ist_admin()));

drop policy if exists "Admins duerfen loeschen" on public.bewertungen;
create policy "Admins duerfen loeschen"
  on public.bewertungen for delete
  to authenticated
  using ((select public.ist_admin()));

grant select, delete on public.bewertungen to authenticated;

-- 4. DICH als Admin eintragen: Ersetze nur DEINE_EMAIL@BEISPIEL.DE durch die E-Mail,
--    mit der du den Benutzer angelegt hast. Die Hochkommas ' ' bleiben stehen.
insert into public.admins (user_id)
select id from auth.users where email = 'DEINE_EMAIL@BEISPIEL.DE'
on conflict do nothing;

-- Kontrolle: Hier sollte jetzt genau 1 Zeile stehen.
select count(*) as anzahl_admins from public.admins;
