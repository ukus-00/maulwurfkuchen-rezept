-- Tempolimit gegen Massen-Einträge für Bewertungen, Bestenliste und Nachbacker-Karte.
-- Voraussetzung: supabase-einrichtung.sql, supabase-highscore.sql und supabase-nachbacker.sql sind schon gelaufen.
-- In Supabase: links "SQL Editor" öffnen, alles hier einfügen und auf "Run" klicken.
-- Mehrfaches Ausführen schadet nicht. Grenzen ändern: Zahlen in Abschnitt 5 anpassen und neu ausführen.
--
-- Was passiert:
--   * Vor jedem neuen Eintrag von der Website zählt die Datenbank, wie viele Einträge
--     derselbe Absender (dieselbe IP-Adresse) in der letzten Stunde schon gemacht hat
--     und wie viele es insgesamt in der letzten Stunde waren.
--   * Ist eine der Grenzen erreicht, wird der Eintrag abgelehnt (Fehler 429 "zu viele Anfragen").
--     Die Website zeigt dann ihre normale Fehlermeldung "Hat nicht geklappt".
--   * Die Gesamt-Grenze hält auch dann, wenn jemand viele verschiedene IP-Adressen benutzt.
--     Mehr als diese Zahl an Einträgen pro Stunde kommt nie durch.
--   * Die IP-Adresse wird nicht gespeichert, nur ein nicht umkehrbarer Fingerabdruck davon
--     (mit geheimem Zufallswert vermischt). Nach 24 Stunden wird er automatisch gelöscht.
--   * Einträge, die du selbst im SQL Editor machst, zählen nicht und werden nie gebremst.

-- 1. Zähl-Tabelle: Wann kam ein Eintrag für welche Tabelle von welchem Absender (Fingerabdruck).
create table if not exists public.eintrag_tempo (
  id          bigint generated always as identity primary key,
  erstellt_am timestamptz not null default now(),
  tabelle     text not null,
  absender    text not null
);
create index if not exists eintrag_tempo_suche on public.eintrag_tempo (tabelle, erstellt_am);

-- 2. Geheimer Zufallswert für den Fingerabdruck. Wird einmal beim ersten Ausführen erzeugt.
create table if not exists public.eintrag_tempo_salz (
  nur_eine_zeile boolean primary key default true check (nur_eine_zeile),
  salz           text not null default gen_random_uuid()::text
);
insert into public.eintrag_tempo_salz default values on conflict do nothing;

-- 3. Sicherheit: Beide Tabellen sind von außen komplett gesperrt (RLS an, keine Regel, keine Rechte).
alter table public.eintrag_tempo enable row level security;
alter table public.eintrag_tempo_salz enable row level security;
revoke all on public.eintrag_tempo from anon, authenticated;
revoke all on public.eintrag_tempo_salz from anon, authenticated;

-- 4. Die Prüfung selbst. Läuft vor jedem neuen Eintrag.
--    Argumente: höchstens X pro Absender und Stunde, höchstens Y insgesamt pro Stunde.
create or replace function public.tempolimit_pruefen()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  pro_absender int := tg_argv[0]::int;
  insgesamt    int := tg_argv[1]::int;
  kopf         json;
  ip           text;
  fingerabdruck text;
begin
  -- Nur Einträge über die Website (Data API) prüfen, nicht deine eigenen im SQL Editor.
  kopf := nullif(current_setting('request.headers', true), '')::json;
  if kopf is null then
    return new;
  end if;

  -- IP-Adresse des Besuchers. cf-connecting-ip setzt Cloudflare vor Supabase selbst.
  -- Fehlt er, den LETZTEN Wert aus x-forwarded-for nehmen: Den ersten kann ein Angreifer
  -- frei erfinden, den letzten hängt der Supabase-Server an.
  ip := nullif(btrim(kopf->>'cf-connecting-ip'), '');
  if ip is null then
    ip := nullif(btrim(reverse(split_part(reverse(coalesce(kopf->>'x-forwarded-for', '')), ',', 1))), '');
  end if;
  ip := coalesce(ip, 'unbekannt');

  select encode(sha256(convert_to(s.salz || '|' || ip, 'UTF8')), 'hex')
    into fingerabdruck
    from public.eintrag_tempo_salz s;

  -- Gleichzeitige Einträge für dieselbe Tabelle nacheinander zählen, damit niemand
  -- mit vielen Anfragen auf einmal durch die Lücke schlüpft.
  perform pg_advisory_xact_lock(hashtext('tempolimit:' || tg_table_name));

  -- Alte Zählungen wegräumen (älter als 24 Stunden).
  delete from public.eintrag_tempo where erstellt_am < now() - interval '24 hours';

  if (select count(*) from public.eintrag_tempo
      where tabelle = tg_table_name
        and erstellt_am > now() - interval '1 hour') >= insgesamt
  or (select count(*) from public.eintrag_tempo
      where tabelle = tg_table_name
        and absender = fingerabdruck
        and erstellt_am > now() - interval '1 hour') >= pro_absender
  then
    -- Sagt der Data API (PostgREST): Antworte mit HTTP 429 "Too Many Requests".
    raise sqlstate 'PGRST' using
      message = json_build_object(
        'code', 'tempolimit',
        'message', 'Zu viele Einträge in kurzer Zeit. Bitte später noch einmal versuchen.')::text,
      detail = json_build_object(
        'status', 429,
        'headers', json_build_object('Retry-After', '3600'))::text;
  end if;

  insert into public.eintrag_tempo (tabelle, absender) values (tg_table_name, fingerabdruck);
  return new;
end;
$$;

revoke all on function public.tempolimit_pruefen() from public, anon, authenticated;

-- 5. Grenzen pro Tabelle: (pro Absender und Stunde, insgesamt pro Stunde).
--    Bewertungen: Ein Besucher bewertet normalerweise einmal.
drop trigger if exists tempolimit on public.bewertungen;
create trigger tempolimit
  before insert on public.bewertungen
  for each row execute function public.tempolimit_pruefen('3', '30');

--    Bestenliste: Wer spielt, versucht es öfter, daher etwas großzügiger.
drop trigger if exists tempolimit on public.highscores;
create trigger tempolimit
  before insert on public.highscores
  for each row execute function public.tempolimit_pruefen('10', '60');

--    Nachbacker-Karte: Ein Besucher trägt normalerweise einen Ort ein.
drop trigger if exists tempolimit on public.nachbacker;
create trigger tempolimit
  before insert on public.nachbacker
  for each row execute function public.tempolimit_pruefen('3', '30');

-- 6. Mail-Kontingent für die Edge Function "neue-bewertung".
--    Die Funktion fragt vor jeder Mail hier nach. Zurück kommt, die wievielte Mail das in der
--    letzten Stunde und in den letzten 24 Stunden wäre. Die Funktion entscheidet dann selbst,
--    ob sie noch schickt (Grenzen stehen in supabase/functions/neue-bewertung/index.ts).
create table if not exists public.mail_protokoll (
  id          bigint generated always as identity primary key,
  erstellt_am timestamptz not null default now()
);
create index if not exists mail_protokoll_zeit on public.mail_protokoll (erstellt_am);
alter table public.mail_protokoll enable row level security;
revoke all on public.mail_protokoll from anon, authenticated;

create or replace function public.mail_kontingent()
returns table (letzte_stunde bigint, letzter_tag bigint)
language plpgsql
security definer
set search_path = ''
as $$
begin
  perform pg_advisory_xact_lock(hashtext('mail_kontingent'));
  delete from public.mail_protokoll where erstellt_am < now() - interval '24 hours';
  insert into public.mail_protokoll default values;
  return query
    select count(*) filter (where m.erstellt_am > now() - interval '1 hour'),
           count(*)
    from public.mail_protokoll m;
end;
$$;

-- Nur die Edge Function (mit dem geheimen Service-Schlüssel) darf das aufrufen, kein Besucher.
revoke all on function public.mail_kontingent() from public, anon, authenticated;
grant execute on function public.mail_kontingent() to service_role;
