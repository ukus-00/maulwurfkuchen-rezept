-- Spanisch als dritte Sprache: Bewertungen, Krümel-Jagd und Nachbacker-Karte dürfen sprache = 'es' speichern.
-- Einmalig in Supabase im „SQL Editor“ ausführen (nur nötig, wenn die Tabellen schon vor der spanischen Version angelegt wurden).
-- Tabellen, die es (noch) nicht gibt, werden übersprungen. Mehrfaches Ausführen schadet nicht.
do $$
declare
  t text;
begin
  foreach t in array array['bewertungen', 'highscores', 'nachbacker'] loop
    if to_regclass('public.' || t) is not null then
      execute format('alter table public.%I drop constraint if exists %I', t, t || '_sprache_check');
      execute format('alter table public.%I add constraint %I check (sprache in (''de'', ''en'', ''es''))', t, t || '_sprache_check');
    end if;
  end loop;
end $$;
