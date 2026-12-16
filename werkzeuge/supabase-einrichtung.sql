-- Einrichtung der Bewertungs-Datenbank für die Maulwurfkuchen-Seite.
-- In Supabase: links "SQL Editor" öffnen, alles hier einfügen und auf "Run" klicken.

-- 1. Tabelle für die Bewertungen
create table if not exists public.bewertungen (
  id          bigint generated always as identity primary key,
  erstellt_am timestamptz not null default now(),
  sterne      smallint not null check (sterne between 1 and 5),
  kommentar   text check (char_length(kommentar) <= 300),
  sprache     text check (sprache in ('de', 'en', 'es'))
);

-- 2. Sicherheit: Row Level Security einschalten.
--    Ohne passende Regel darf von außen niemand etwas lesen oder ändern.
alter table public.bewertungen enable row level security;

-- 3. Regel: Gäste (anonym) dürfen NUR neue Bewertungen hinzufügen.
--    Lesen, Ändern und Löschen dürfen sie nicht. Die Kommentare siehst nur du im Dashboard.
drop policy if exists "Gaeste duerfen bewerten" on public.bewertungen;
create policy "Gaeste duerfen bewerten"
  on public.bewertungen for insert
  to anon
  with check (sterne between 1 and 5);

grant insert on public.bewertungen to anon;

-- 4. Öffentlich abrufbar ist nur die Statistik: Anzahl und Durchschnitt.
create or replace function public.bewertung_statistik()
returns table (anzahl bigint, durchschnitt numeric)
language sql
stable
security definer
set search_path = ''
as $$
  select count(*), round(avg(sterne)::numeric, 1)
  from public.bewertungen;
$$;

revoke all on function public.bewertung_statistik() from public;
grant execute on function public.bewertung_statistik() to anon;
