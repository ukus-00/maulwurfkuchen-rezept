-- Bestenliste für das Spiel "Krümel-Jagd" auf der Maulwurfkuchen-Seite.
-- Voraussetzung: supabase-einrichtung.sql und supabase-admin.sql sind schon gelaufen.
-- In Supabase: links "SQL Editor" öffnen, alles hier einfügen und auf "Run" klicken.
--
-- Mehrfaches Ausführen schadet nicht. Wer die Bestenliste schon vorher eingerichtet hat,
-- führt diese Datei einfach noch einmal aus: Dann gilt ab sofort
--   * Neue Einträge sind erst öffentlich, wenn du sie im Admin-Bereich freigibst.
--   * Mehr als 100 Punkte werden abgelehnt (in 30 Sekunden sind selbst mit
--     perfektem Spiel kaum mehr als 90 möglich).
--   * Gäste können beim Eintragen nur Name, Punkte und Sprache mitschicken,
--     also weder sich selbst freigeben noch das Datum fälschen.
-- Schon vorhandene Einträge werden dabei einmalig freigegeben, damit die Liste nicht leer wird.
-- Prüf sie danach im Admin-Bereich und lösch, was nicht stimmen kann.

-- 1. Tabelle für die Einträge
create table if not exists public.highscores (
  id          bigint generated always as identity primary key,
  erstellt_am timestamptz not null default now(),
  name        text not null check (char_length(btrim(name)) between 1 and 20),
  punkte      smallint not null,
  sprache     text check (sprache in ('de', 'en', 'es'))
);

-- 1a. Freigabe: Neue Einträge sind erst nach deiner Freigabe öffentlich.
--     Nur beim allerersten Anlegen der Spalte werden alte Einträge freigegeben.
do $$
begin
  if not exists (
    select 1 from information_schema.columns
    where table_schema = 'public' and table_name = 'highscores' and column_name = 'freigegeben'
  ) then
    alter table public.highscores add column freigegeben boolean not null default false;
    update public.highscores set freigegeben = true;
  end if;
end $$;

-- 1b. Punkte-Grenze: 1 bis 100. "not valid" heißt: Alte Einträge mit mehr Punkten
--     bleiben vorerst stehen (du kannst sie im Admin-Bereich löschen), neue werden geprüft.
alter table public.highscores drop constraint if exists highscores_punkte_check;
alter table public.highscores add constraint highscores_punkte_check check (punkte between 1 and 100) not valid;

-- 2. Sicherheit: Row Level Security einschalten.
alter table public.highscores enable row level security;

-- 3. Gäste (anonym) dürfen NUR neue, noch nicht freigegebene Einträge hinzufügen,
--    nicht lesen, ändern oder löschen.
drop policy if exists "Gaeste duerfen eintragen" on public.highscores;
create policy "Gaeste duerfen eintragen"
  on public.highscores for insert
  to anon
  with check (
    freigegeben = false
    and punkte between 1 and 100
    and char_length(btrim(name)) between 1 and 20
  );

-- Gäste dürfen nur diese drei Spalten befüllen. id, erstellt_am und freigegeben setzt die Datenbank.
-- (Supabase gibt neuen Tabellen sonst automatisch alle Rechte, RLS bleibt aber der eigentliche Schutz.)
revoke all on public.highscores from anon;
grant insert (name, punkte, sprache) on public.highscores to anon;

-- 4. Öffentlich abrufbar sind nur Name und Punkte der besten 5 FREIGEGEBENEN Einträge.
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
  where h.freigegeben
    and h.punkte between 1 and 100
  order by h.punkte desc, h.erstellt_am asc
  limit 5;
$$;

revoke all on function public.highscore_liste() from public;
grant execute on function public.highscore_liste() to anon, authenticated;

-- 5. Admin-Bereich: Nur du darfst alle Einträge sehen, freigeben und unpassende löschen.
drop policy if exists "Admins duerfen Highscores lesen" on public.highscores;
create policy "Admins duerfen Highscores lesen"
  on public.highscores for select
  to authenticated
  using ((select public.ist_admin()));

drop policy if exists "Admins duerfen Highscores freigeben" on public.highscores;
create policy "Admins duerfen Highscores freigeben"
  on public.highscores for update
  to authenticated
  using ((select public.ist_admin()))
  with check ((select public.ist_admin()));

drop policy if exists "Admins duerfen Highscores loeschen" on public.highscores;
create policy "Admins duerfen Highscores loeschen"
  on public.highscores for delete
  to authenticated
  using ((select public.ist_admin()));

grant select, delete on public.highscores to authenticated;
-- Ändern darf auch der Admin nur die Freigabe, nicht Name oder Punkte.
revoke update on public.highscores from authenticated;
grant update (freigegeben) on public.highscores to authenticated;
