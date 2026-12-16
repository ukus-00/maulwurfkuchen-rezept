-- Bestenliste für das Spiel "Krümel-Jagd" auf der Maulwurfkuchen-Seite.
-- Voraussetzung: supabase-einrichtung.sql und supabase-admin.sql sind schon gelaufen.
-- In Supabase: links "SQL Editor" öffnen, alles hier einfügen und auf "Run" klicken.

-- 1. Tabelle für die Einträge
create table if not exists public.highscores (
  id          bigint generated always as identity primary key,
  erstellt_am timestamptz not null default now(),
  name        text not null check (char_length(btrim(name)) between 1 and 20),
  punkte      smallint not null check (punkte between 0 and 200),
  sprache     text check (sprache in ('de', 'en', 'es'))
);

-- 2. Sicherheit: Row Level Security einschalten.
alter table public.highscores enable row level security;

-- 3. Gäste (anonym) dürfen NUR neue Einträge hinzufügen, nicht lesen, ändern oder löschen.
drop policy if exists "Gaeste duerfen eintragen" on public.highscores;
create policy "Gaeste duerfen eintragen"
  on public.highscores for insert
  to anon
  with check (punkte between 0 and 200 and char_length(btrim(name)) between 1 and 20);

grant insert on public.highscores to anon;

-- 4. Öffentlich abrufbar sind nur Name und Punkte der besten 5.
--    Bei Gleichstand liegt vorne, wer die Punkte zuerst erreicht hat.
create or replace function public.highscore_liste()
returns table (name text, punkte smallint)
language sql
stable
security definer
set search_path = ''
as $$
  select h.name, h.punkte
  from public.highscores h
  order by h.punkte desc, h.erstellt_am asc
  limit 5;
$$;

revoke all on function public.highscore_liste() from public;
grant execute on function public.highscore_liste() to anon, authenticated;

-- 5. Admin-Bereich: Nur du darfst alle Einträge sehen und z. B. unpassende Namen löschen.
drop policy if exists "Admins duerfen Highscores lesen" on public.highscores;
create policy "Admins duerfen Highscores lesen"
  on public.highscores for select
  to authenticated
  using ((select public.ist_admin()));

drop policy if exists "Admins duerfen Highscores loeschen" on public.highscores;
create policy "Admins duerfen Highscores loeschen"
  on public.highscores for delete
  to authenticated
  using ((select public.ist_admin()));

grant select, delete on public.highscores to authenticated;
