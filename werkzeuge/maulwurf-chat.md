# Rezept-Chatbot „Maulwurf“ / „Mole“ einrichten

Ablauf: Gast tippt unten rechts auf **Frag den Maulwurf** (englisch: **Ask Mole**) und stellt eine
Frage → die Website schickt sie an die **Edge Function** `maulwurf-chat` bei Supabase → die Funktion
lädt `rezept.json` von der Website und fragt **Claude** (Anthropic) → die Antwort erscheint im Chat.

Der Maulwurf beantwortet nur Fragen zum Rezept: Mengen und Umrechnungen, andere Wörter für Zutaten,
Ersatz, Allergene und die Zubereitungsschritte. Ändert sich `rezept.json`, weiß er das nach spätestens
10 Minuten von selbst.

Der API-Schlüssel liegt nur bei Supabase, nie in `index.html`. Gespeichert wird nichts: Fragen und
Antworten gehen nur an Anthropic und zurück an den Gast.

## 1. Anthropic-Konto und API-Schlüssel (einmalig, ca. 5 Minuten)

1. Auf https://platform.claude.com ein Konto anlegen (das ist getrennt von claude.ai).
2. Unter **Billing** ein kleines Guthaben aufladen, z. B. 5 €. Eine Frage kostet etwa 2 bis 3 Cent.
3. Unter **Settings → Limits** ein monatliches Ausgabenlimit setzen, z. B. 5 €.
   Dann kann der Chat nie mehr kosten, egal wie viele Leute fragen.
4. **API Keys** → **Create Key** → Name z. B. `maulwurfkuchen` → Schlüssel (`sk-ant-...`) kopieren.
   Er wird nur einmal angezeigt. Nicht in den Chat oder auf GitHub kopieren!

## 2. Schlüssel in Supabase hinterlegen

Supabase → **Edge Functions** → **Secrets** → neuer Eintrag:

| Name                | Wert                              |
|---------------------|-----------------------------------|
| `ANTHROPIC_API_KEY` | der `sk-ant-...`-Schlüssel aus 1. |

## 3. Funktion anlegen

1. **Edge Functions** → **Deploy a new function** → **Via Editor**.
2. Name: `maulwurf-chat` (genau so).
3. Den Inhalt von `supabase/functions/maulwurf-chat/index.ts` komplett einfügen → **Deploy**.
4. In der Funktion auf **Settings** wechseln, den Schalter **„Verify JWT with legacy secret“**
   ausschalten und **Save changes** klicken. Grund: Gäste sind nicht eingeloggt.

## 4. Chat auf der Website einschalten

In `supabase-einstellungen.js` die Zeile

```js
window.MAULWURF_CHAT = false;
```

auf `true` ändern. Nach ein bis zwei Minuten erscheint unten rechts der Maulwurf.

## 5. Testen und Kosten im Blick

- Auf der Website „Was ist Sahnesteif?“ fragen. Auf Englisch umschalten: dort heißt er **Mole**.
- In GoatCounter erscheinen die Fragen als **chat-frage-de** und **chat-frage-en** (nur die Anzahl, nicht der Text).
- Verbrauch und Kosten: https://platform.claude.com → **Usage** / **Cost**.

Klappt etwas nicht: **Edge Functions** → `maulwurf-chat` → **Logs**.

| Meldung im Log                      | Ursache                                                       |
|-------------------------------------|---------------------------------------------------------------|
| `ANTHROPIC_API_KEY ungültig oder fehlt` | Secret fehlt oder falsch kopiert                          |
| `Anthropic-Fehler 400` oder `429`   | meist Guthaben leer oder Ausgabenlimit erreicht               |
| `Rezept nicht ladbar`               | Website gerade nicht erreichbar                               |
| gar kein Eintrag                    | Funktionsname falsch oder JWT-Schalter noch an                |

## Schutz vor Missbrauch

- Pro Besucher höchstens 20 Fragen in 10 Minuten, jede Frage höchstens 500 Zeichen.
- Nur die Website (maulwurfcake.de) darf den Chat aus dem Browser benutzen.
- Das Ausgabenlimit aus Schritt 1 ist die wichtigste Bremse.

## Chat wieder abschalten

`window.MAULWURF_CHAT = false;` setzen. Wer ganz sicher gehen will, löscht zusätzlich den
API-Schlüssel in der Claude Console.
