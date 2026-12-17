# Mail bei neuer Bewertung einrichten

Ablauf: Gast gibt Sterne → neue Zeile in `bewertungen` → **Database Webhook** ruft die
**Edge Function** `neue-bewertung` auf → die Funktion schickt über **Resend** eine Mail an dich.

Eine Edge Function ist ein kleines Stück Server-Code, das bei Supabase läuft. Anders als
`index.html` sieht kein Gast diesen Code, deshalb dürfen dort geheime Schlüssel benutzt werden.

## 1. Resend-Konto (einmalig, ca. 3 Minuten)

1. Auf https://resend.com kostenlos registrieren, **mit der Adresse, an die die Mails gehen sollen**.
2. Links **API Keys** → **Create API Key** → Name z. B. `maulwurfkuchen`, Berechtigung „Sending access“.
3. Den Schlüssel (`re_...`) kopieren. Er wird nur einmal angezeigt.

Ohne eigene Domain verschickt Resend vom Test-Absender `onboarding@resend.dev`. Der darf
**nur an deine eigene Resend-Adresse** senden. Für Benachrichtigungen an dich reicht das genau.

## 2. Geheimnisse in Supabase hinterlegen

Supabase → **Edge Functions** → **Secrets** → drei Einträge anlegen:

| Name                | Wert                                                        |
|---------------------|-------------------------------------------------------------|
| `RESEND_API_KEY`    | der `re_...`-Schlüssel aus Schritt 1                        |
| `MAIL_AN`           | deine Resend-Adresse                                        |
| `WEBHOOK_GEHEIMNIS` | ein langes Zufallswort, z. B. 30 beliebige Buchstaben/Zahlen |

Das Zufallswort brauchst du in Schritt 4 noch einmal.

## 3. Funktion anlegen

1. **Edge Functions** → **Deploy a new function** → **Via Editor**.
2. Name: `neue-bewertung` (genau so).
3. Den Inhalt von `supabase/functions/neue-bewertung/index.ts` komplett einfügen → **Deploy**.
4. In der Funktion auf den Reiter **Settings** wechseln, den Schalter **„Verify JWT with legacy secret“**
   (früher „Enforce JWT verification“) ausschalten und **Save changes** klicken. Grund: Der Webhook meldet sich mit dem Zufallswort an, nicht mit einem Login.

## 4. Database Webhook anlegen

1. **Integrations** → **Database Webhooks** (in älteren Ansichten: **Database** → **Webhooks**).
   Falls gefragt: **Enable webhooks**.
2. **Create a new hook**:
   - Name: `mail-bei-bewertung`
   - Table: `bewertungen`
   - Events: nur **Insert**
   - Type: **Supabase Edge Functions**, Funktion `neue-bewertung`, Method `POST`
   - Bei **HTTP Headers** einen Header hinzufügen:
     Name `x-webhook-geheimnis`, Wert = dein Zufallswort aus Schritt 2
3. **Create webhook**.

## 5. Testen

Auf der Website eine Bewertung abgeben. Nach ein paar Sekunden sollte die Mail da sein
(auch im Spam-Ordner nachsehen). Klappt es nicht:

- **Edge Functions** → `neue-bewertung` → **Logs**:
  - `401` → Header-Name oder Zufallswort im Webhook stimmt nicht mit dem Secret überein.
  - `Resend-Fehler 403` → `MAIL_AN` ist nicht deine Resend-Adresse.
  - `Resend-Fehler 401` → `RESEND_API_KEY` falsch kopiert.
- Kein Log-Eintrag → Webhook prüfen (Tabelle, Event „Insert“, JWT-Schalter aus).

Mail-Limit: Die Funktion schickt höchstens 10 Mails pro Stunde und 30 pro Tag, damit eine Flut
von Bewertungen nicht hunderte Mails auslöst. Dafür einmalig `werkzeuge/supabase-tempolimit.sql`
ausführen, siehe `werkzeuge/schutz-vor-massen-eintraegen.md`.

Ändert sich der Code später, in Schritt 3 einfach den neuen Inhalt einfügen und erneut **Deploy** klicken.
