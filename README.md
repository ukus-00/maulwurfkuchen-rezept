# Maulwurfkuchen – Rezept-Website

Kleine Website für die Weihnachtsfeier im KAOS Berlin. Gäste scannen den QR-Code neben dem Kuchen und sehen Zutaten und Zubereitung, inklusive PDF-Download.

- Inhalt ändern: `rezept.json` bearbeiten
- Neu bauen: `python3 werkzeuge/bauen.py` (erzeugt `index.html`, `rezept.pdf`, `recipe-en.pdf`, `qr-code.png`), danach `python3 werkzeuge/aushang.py` (A4-Aushang)
- Website: https://ukus-00.github.io/maulwurfkuchen-rezept/
- Offline nehmen: Settings → Pages → Unpublish site, oder das Repository löschen
- Admin-Bereich (nur für Nico, Login über Supabase): `admin.html`, Datenbank-Regeln in `werkzeuge/supabase-admin.sql`
- Statistik im Admin-Bereich: Sterne kommen aus Supabase, Besuche aus den öffentlichen GoatCounter-Zählern. Dafür in GoatCounter unter Settings „Allow adding visitor counts on your website“ einschalten. Kein GoatCounter-API-Token in die Seite schreiben!
