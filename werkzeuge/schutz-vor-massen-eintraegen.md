# Schutz vor Massen-Einträgen einrichten

Bewertungen, Bestenliste und Nachbacker-Karte nehmen Einträge von jedem Besucher an. Ohne Bremse
könnte jemand mit einem kleinen Programm in Minuten tausende Einträge schicken: Der Sterne-Schnitt
wäre kaputt, die Karte voller falscher Orte, der Admin-Bereich verstopft, und jede Bewertung würde
dir eine Mail schicken.

Dieser Schutz hat zwei Teile:

| Teil | Wo | Was er tut |
|------|----|------------|
| **Tempolimit** | Datenbank (`werkzeuge/supabase-tempolimit.sql`) | Nimmt pro Absender und pro Stunde nur wenige Einträge an, und insgesamt nie mehr als eine feste Zahl pro Stunde. |
| **Mail-Limit** | Edge Function `neue-bewertung` | Schickt höchstens 10 Mails pro Stunde und 30 pro Tag, egal wie viele Bewertungen ankommen. |

## Grenzen

| Tabelle | pro Absender (IP) und Stunde | insgesamt pro Stunde |
|---------|------------------------------|----------------------|
| `bewertungen` (Sterne) | 3 | 30 |
| `highscores` (Bestenliste) | 10 | 60 |
| `nachbacker` (Karte) | 3 | 30 |
| Mails an dich | – | 10 pro Stunde, 30 pro Tag |

Ändern: Für die Tabellen die Zahlen in Abschnitt 5 von `supabase-tempolimit.sql` anpassen und die
Datei neu ausführen. Für die Mails `MAILS_PRO_STUNDE` und `MAILS_PRO_TAG` oben in
`supabase/functions/neue-bewertung/index.ts` ändern und die Funktion neu deployen.

Wird eine Grenze erreicht, lehnt die Datenbank den Eintrag mit Fehler 429 ab und die Website zeigt
ihre normale Fehlermeldung. Nach spätestens einer Stunde geht es wieder. Bewertungen über dem
Mail-Limit werden ganz normal gespeichert, du bekommst nur keine Mail dafür. Die letzte erlaubte Mail
sagt dir Bescheid („Mail-Limit erreicht“). Alles Weitere siehst du im Admin-Bereich.

## Schritt 1: Tempolimit in der Datenbank (ca. 1 Minute)

1. Supabase → links **SQL Editor** → **New query**.
2. Den kompletten Inhalt von `werkzeuge/supabase-tempolimit.sql` einfügen → **Run**.
3. Es sollte „Success. No rows returned“ erscheinen.

Voraussetzung: `supabase-einrichtung.sql`, `supabase-highscore.sql` und `supabase-nachbacker.sql`
sind schon gelaufen. Mehrfaches Ausführen schadet nicht.

## Schritt 2: Neue Mail-Funktion deployen (ca. 1 Minute)

1. Supabase → **Edge Functions** → `neue-bewertung` → Reiter **Code**.
2. Den Inhalt durch den neuen Inhalt von `supabase/functions/neue-bewertung/index.ts` ersetzen → **Deploy**.

Neue Secrets brauchst du nicht. Die Adresse (`SUPABASE_URL`) und den geheimen Schlüssel
(`SUPABASE_SECRET_KEYS`, bei älteren Projekten `SUPABASE_SERVICE_ROLE_KEY`) stellt Supabase
jeder Edge Function automatisch bereit. Damit fragt die Funktion vor jeder Mail die Datenbank,
die wievielte Mail das wäre.

Wichtig: Erst Schritt 1, dann Schritt 2. Fehlt die Datenbank-Funktion, zählt die Mail-Funktion
ersatzweise selbst mit. Das bremst auch, ist aber ungenauer (der Zähler beginnt bei jedem
Neustart der Funktion von vorn). In den Logs steht dann „Mail-Kontingent: unerwartete Antwort 404“.

## Schritt 3: Prüfen

1. **SQL Editor**, neue Abfrage:

   ```sql
   select event_object_table as tabelle, trigger_name
   from information_schema.triggers
   where trigger_name = 'tempolimit';
   ```

   Es sollten drei Zeilen kommen: `bewertungen`, `highscores`, `nachbacker`.

2. Auf der Website wie gewohnt eine Bewertung abgeben. Sie sollte durchgehen, und die Mail sollte
   wie immer kommen.

3. Optional, im **SQL Editor**: `select tabelle, count(*) from public.eintrag_tempo group by tabelle;`
   zeigt, wie viele Einträge in den letzten 24 Stunden gezählt wurden.

## Was gespeichert wird

Nicht die IP-Adresse, sondern nur ein Fingerabdruck daraus (SHA-256, mit einem geheimen Zufallswert
vermischt) plus Zeitpunkt, in der Tabelle `eintrag_tempo`. Er ist nicht mit dem eigentlichen Eintrag
verknüpft und wird nach 24 Stunden automatisch gelöscht. Die Datenschutzerklärung erwähnt das im
Abschnitt „Personenbezogene Daten“.

## Grenzen des Schutzes

- Wer viele verschiedene IP-Adressen benutzt, umgeht die Grenze pro Absender. Die Gesamt-Grenze hält
  aber immer: Mehr als 30 Bewertungen (60 Bestenlisten-, 30 Karten-Einträge) pro Stunde kommen nie
  durch. Im schlimmsten Fall sind die Formulare dann für eine Stunde für alle gesperrt, statt dass
  die Datenbank vollläuft.
- Eingetragene Spam-Einträge entfernst du wie bisher im Admin-Bereich.
- Einträge, die du selbst im SQL Editor machst, werden nie gebremst.
