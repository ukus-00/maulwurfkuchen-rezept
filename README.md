# Maulwurfkuchen – Rezept-Website

Kleine Website für die Weihnachtsfeier im KAOS Berlin. Gäste scannen den QR-Code neben dem Kuchen und sehen Zutaten und Zubereitung, inklusive PDF-Download.

- Inhalt ändern: `rezept.json` bearbeiten
- Datenschutzerklärung: Texte und Angaben zum Verantwortlichen (Name, E-Mail) in `rechtliches.json`, daraus entsteht `datenschutz.html`. Wer einen neuen Dienst einbaut, ergänzt ihn dort.
- Neu bauen: `python3 werkzeuge/bauen.py` (erzeugt `index.html`, `en.html`, `es.html`, `datenschutz.html`, `rezept.pdf`, `recipe-en.pdf`, `receta-es.pdf`, `qr-code.png`), danach `python3 werkzeuge/aushang.py` (A4-Aushang)
- Website: https://maulwurfcake.de/
- Design (Kochbuch-Stil): Farben und Schriften in `style.css`, Schriften Playfair Display und Inter liegen selbst gehostet in `schriften/` (SIL Open Font License, keine Verbindung zu Google). Drucken und Kochmodus (Bildschirm bleibt an) in `kochhilfe.js`.
- Offline nehmen: Settings → Pages → Unpublish site, oder das Repository löschen
- Admin-Bereich (nur für Nico, Login über Supabase): `admin.html`, Datenbank-Regeln in `werkzeuge/supabase-admin.sql`
- Rezept-Chatbot „Maulwurf“ (EN: „Mole“, ES: „Topo“), beantwortet Fragen zum Rezept ohne KI und kostenlos aus `faq.json` und `rezept.json`: Logik in `maulwurf.js`, Anleitung in `werkzeuge/maulwurf-chat.md`
- Mail an Nico bei neuer Bewertung: Edge Function in `supabase/functions/neue-bewertung/`, Einrichtung in `werkzeuge/mail-bei-bewertung.md`
- Schutz vor Massen-Einträgen (Tempolimit für Bewertungen, Bestenliste und Karte, höchstens 10 Mails pro Stunde und 30 pro Tag): `werkzeuge/supabase-tempolimit.sql`, Einrichtung in `werkzeuge/schutz-vor-massen-eintraegen.md`

## Tests

Die Tests prüfen Rezeptdaten, PDFs, QR-Code, die Website im Browser (Sprache, Design, PDF-Download, Bewertung, Nachricht an Nico, Chatbot, Portionsrechner, Kochbuch-Design, Nachbacker-Karte) und den Admin-Bereich. Dazu kommen übergreifende Prüfungen in `tests/test_qualitaet.py` (keine fremden Server ohne Eintrag in der Datenschutzerklärung, Handy-Ansicht ab 320 Pixel Breite, alt-Texte, Fotogrößen, Datenbank-Regeln) und die Mail-Funktion in `tests/neue_bewertung_test.ts` (braucht [Deno](https://deno.com), wird lokal sonst übersprungen). Supabase, GoatCounter, Web3Forms und Resend werden dabei nur simuliert, echte Daten bleiben unberührt.

```
pip install -r tests/requirements.txt
python3 -m pytest tests
```

Auf GitHub laufen sie automatisch bei jedem Push und Pull Request (Reiter „Actions“). `bauen.py` hängt an eigene CSS-, JavaScript- und Kartendateien eine Versionsnummer (`spiel.js?v=1a2b3c4d`), damit Browser nach einem Update nicht die alten Dateien aus ihrem Speicher nehmen. Schlägt `test_index_html_ist_aktuell` fehl, wurde `rezept.json` geändert, ohne `python3 werkzeuge/bauen.py` laufen zu lassen.

## Sprachen (Deutsch, Englisch, Spanisch)

- Umschalter DE / EN / ES oben rechts. Die Wahl merkt sich der Browser; beim ersten Besuch entscheidet die Sprache des Geräts (Deutsch und Spanisch, sonst Englisch).
- Alle Texte stehen je Sprache in `rezept.json`, `faq.json` (Chatbot) und `rechtliches.json` (Datenschutzerklärung) unter `de`, `en` und `es`. Welche Sprachen gebaut werden, steht oben in `werkzeuge/bauen.py` (`SPRACHEN`).
- Spanisch in der Datenbank: Wurden die Supabase-Tabellen vor der spanischen Version angelegt, einmalig `werkzeuge/supabase-spanisch.sql` im „SQL Editor“ ausführen. Sonst schlagen Bewertungen, Bestenliste und Nachbacker-Karte auf Spanisch fehl.
- Die Datenschutzerklärung auf Englisch und Spanisch ist eine Übersetzung, verbindlich ist die deutsche Fassung.

## Portionsrechner, Einkaufsliste und Vorschau beim Teilen

- Backformen, Texte und Einzahl/Mehrzahl (z. B. „Ei“/„Eier“) stehen in `rezept.json` unter `rechner`, die Logik in `rechner.js`, das Aussehen in `rechner.css`.
- `bauen.py` erzeugt neben `index.html` auch `en.html` und `es.html`: gleiche Seite, startet auf Englisch bzw. Spanisch und hat eine passende Vorschau beim Teilen. Englische Links also als https://maulwurfcake.de/en.html teilen, spanische als https://maulwurfcake.de/es.html.
- Texte der Vorschau stehen in `rezept.json` unter `teilen`. Die Vorschaubilder (`fotos/teilen-de.jpg`, `fotos/teilen-en.jpg`, `fotos/teilen-es.jpg`) neu erzeugen mit `python3 werkzeuge/teilen_bilder.py`.

## Krümel-Jagd (Hau den Maulwurf) mit Bestenliste

- Kleines Spiel unter dem Rezept: 30 Sekunden, jeder Maulwurf bringt 1 Krümel, die goldene Banane 3. Logik in `spiel.js`, Aussehen in `spiel.css`, Texte in `rezept.json` unter `spiel`, Spieldauer in `werkzeuge/bauen.py` (`SPIEL_DAUER`).
- Die besten 5 stehen in der Bestenliste neben dem Spiel, Platz 1 zusätzlich direkt unter dem Rezepttitel. Wer am Ende vorne liegt, bekommt das nächste Stück.
- Einmalig einrichten: In Supabase im „SQL Editor“ den Inhalt von `werkzeuge/supabase-highscore.sql` ausführen. Vorher erscheint die Bestenliste ohne Einträge und Eintragen schlägt fehl.
- Schutz gegen gefälschte Einträge: Neue Einträge sind erst öffentlich, wenn du sie im Admin-Bereich unter „Krümel-Jagd“ mit „Freigeben“ bestätigst („Verbergen“ nimmt sie wieder raus). Die Datenbank nimmt höchstens 100 Punkte an (in 30 Sekunden sind selbst mit perfektem Spiel kaum mehr als 90 möglich). Gäste können nur Name, Punkte und Sprache schicken, sich also nicht selbst freigeben. Ändert sich die Spieldauer, die Grenze in `werkzeuge/supabase-highscore.sql`, `spiel.js` und `admin.html` (`MAX_PUNKTE`) anpassen.
- Wurde die Bestenliste vor diesem Schutz eingerichtet: `werkzeuge/supabase-highscore.sql` einfach noch einmal im „SQL Editor“ ausführen. Alte Einträge werden dabei einmalig freigegeben, Einträge mit mehr als 100 Punkten aber nicht mehr öffentlich angezeigt.
- Unpassende Namen löschst du im Admin-Bereich unter „Krümel-Jagd“.

## Schneefall-Modus (Schokostreusel zur Weihnachtszeit)

- Vom 1. Dezember bis 6. Januar rieseln Schokostreusel über die Seite. Außerhalb dieser Zeit passiert nichts, auch der Knopf bleibt versteckt.
- Der Knopf 🍫 oben rechts schaltet sie mit einem Klick ab und wieder an, die Wahl merkt sich der Browser.
- Wer im Gerät „Bewegung reduzieren“ eingestellt hat, sieht sie erst nach einem Klick. Im Kochmodus, während der Krümel-Jagd und beim Drucken machen sie Pause.
- Logik und Zeitraum (`VON`, `BIS`) in `streusel.js`, Aussehen am Ende von `style.css`.

## Nachbacker-Karte

- Wer nachbackt, trägt seinen Ort ein und erscheint als Punkt auf der Karte (Deutschland, Österreich, Schweiz). Darunter erscheint eine zweite Karte für Spanien und Portugal, sobald dort jemand gebacken hat. Orte weiter weg stehen unter „Außerhalb der Karte“. Gespeichert wird nur der Ort, kein Name.
- Kein Kartendienst: Die Karten (`karte-dach.svg`, `karte-iberien.svg`) und die Ortsliste (`staedte.json`, rund 4.600 Orte ab 5.000 Einwohnern auf den Karten plus große Städte weltweit) liegen direkt auf der Website. Logik in `nachbacker.js`, Aussehen in `karte.css`, Texte in `rezept.json` unter `karte`.
- Auf der Karte erscheinen nur Orte aus `staedte.json`. Was jemand an der Seite vorbei in die Datenbank schreibt, taucht also nie öffentlich auf.
- Einmalig einrichten: In Supabase im „SQL Editor“ den Inhalt von `werkzeuge/supabase-nachbacker.sql` ausführen. Vorher zeigt die Karte keine Punkte, und Eintragen schlägt fehl.
- Unpassende oder doppelte Einträge löschst du im Admin-Bereich unter „Nachbacker-Karte“.
- Karte und Ortsliste neu erzeugen (nur nötig, wenn du den Ausschnitt oder die Ortsauswahl ändern willst): Anleitung oben in `werkzeuge/karte_bauen.py`. Quellen: Natural Earth (gemeinfrei) und GeoNames (CC BY 4.0, Hinweis steht unter der Karte).
