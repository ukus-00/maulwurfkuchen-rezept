# Maulwurfkuchen – Rezept-Website

Kleine Website für die Weihnachtsfeier im KAOS Berlin. Gäste scannen den QR-Code neben dem Kuchen und sehen Zutaten und Zubereitung, inklusive PDF-Download.

- Inhalt ändern: `rezept.json` bearbeiten
- Impressum und Datenschutz: Texte und eigene Angaben (Name, Anschrift, E-Mail) in `rechtliches.json`, daraus entstehen `impressum.html` und `datenschutz.html`. Wer einen neuen Dienst einbaut, ergänzt ihn dort.
- Neu bauen: `python3 werkzeuge/bauen.py` (erzeugt `index.html`, `impressum.html`, `datenschutz.html`, `rezept.pdf`, `recipe-en.pdf`, `qr-code.png`), danach `python3 werkzeuge/aushang.py` (A4-Aushang)
- Website: https://maulwurfcake.de/
- Offline nehmen: Settings → Pages → Unpublish site, oder das Repository löschen
- Admin-Bereich (nur für Nico, Login über Supabase): `admin.html`, Datenbank-Regeln in `werkzeuge/supabase-admin.sql`
- Mail an Nico bei neuer Bewertung: Edge Function in `supabase/functions/neue-bewertung/`, Einrichtung in `werkzeuge/mail-bei-bewertung.md`

## Tests

Die Tests prüfen Rezeptdaten, PDFs, QR-Code, die Website im Browser (Sprache, Design, PDF-Download, Bewertung, Nachricht an Nico) und den Admin-Bereich. Supabase, GoatCounter und Web3Forms werden dabei nur simuliert, echte Daten bleiben unberührt.

```
pip install -r tests/requirements.txt
python3 -m pytest tests
```

Auf GitHub laufen sie automatisch bei jedem Push und Pull Request (Reiter „Actions“). Schlägt `test_index_html_ist_aktuell` fehl, wurde `rezept.json` geändert, ohne `python3 werkzeuge/bauen.py` laufen zu lassen.
