-- Nachbacker-Karte auf der Maulwurfkuchen-Seite: Wer nachbackt, trägt seinen Ort ein.
-- Voraussetzung: supabase-einrichtung.sql und supabase-admin.sql sind schon gelaufen.
-- In Supabase: links "SQL Editor" öffnen, alles hier einfügen und auf "Run" klicken.

-- 1. Tabelle für die Einträge. Gespeichert wird nur der Ort, kein Name.
create table if not exists public.nachbacker (
  id          bigint generated always as identity primary key,
  erstellt_am timestamptz not null default now(),
  stadt       text not null check (char_length(btrim(stadt)) between 2 and 80),
  sprache     text check (sprache in ('de', 'en', 'es'))
);

-- 2. Sicherheit: Row Level Security einschalten.
alter table public.nachbacker enable row level security;

-- 3. Gäste (anonym) dürfen NUR neue Einträge hinzufügen, nicht lesen, ändern oder löschen.
drop policy if exists "Gaeste duerfen nachbacken" on public.nachbacker;
create policy "Gaeste duerfen nachbacken"
  on public.nachbacker for insert
  to anon
  with check (char_length(btrim(stadt)) between 2 and 80);

grant insert on public.nachbacker to anon;

-- 4. Öffentlich abrufbar ist nur, wie oft an welchem Ort gebacken wurde (ohne Zeitpunkt).
--    Die Seite zeigt davon nur Orte, die in ihrer eigenen Ortsliste (staedte.json) stehen.
create or replace function public.nachbacker_karte()
returns table (stadt text, anzahl bigint)
language sql
stable
security definer
set search_path = ''
as $$
  select n.stadt, count(*) as anzahl
  from public.nachbacker n
  group by n.stadt
  order by anzahl desc, n.stadt
  limit 2000;
$$;

revoke all on function public.nachbacker_karte() from public;
grant execute on function public.nachbacker_karte() to anon, authenticated;

-- 5. Admin-Bereich: Nur du darfst alle Einträge sehen und unpassende löschen.
drop policy if exists "Admins duerfen Nachbacker lesen" on public.nachbacker;
create policy "Admins duerfen Nachbacker lesen"
  on public.nachbacker for select
  to authenticated
  using ((select public.ist_admin()));

drop policy if exists "Admins duerfen Nachbacker loeschen" on public.nachbacker;
create policy "Admins duerfen Nachbacker loeschen"
  on public.nachbacker for delete
  to authenticated
  using ((select public.ist_admin()));

grant select, delete on public.nachbacker to authenticated;
