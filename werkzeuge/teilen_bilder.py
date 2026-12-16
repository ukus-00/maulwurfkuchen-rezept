"""Erzeugt die Vorschaubilder für geteilte Links (WhatsApp, Signal, Facebook, X …):
fotos/teilen-de.jpg, fotos/teilen-en.jpg und fotos/teilen-es.jpg, je 1200 × 630 Pixel.

Nur nötig, wenn sich das Foto oder der Titel ändert.
Aufruf im Hauptordner:  python3 werkzeuge/teilen_bilder.py
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ORDNER = Path(__file__).resolve().parent.parent
r = json.loads((ORDNER / "rezept.json").read_text(encoding="utf-8"))
B, H = 1200, 630
GRUEN = (31, 92, 58)


def schrift(groesse, fett=True):
    namen = ["DejaVuSans-Bold.ttf", "Arial Bold.ttf", "arialbd.ttf"] if fett else ["DejaVuSans.ttf", "Arial.ttf", "arial.ttf"]
    for name in namen:
        for ordner in ("/usr/share/fonts/truetype/dejavu/", "/Library/Fonts/", "C:/Windows/Fonts/", ""):
            try:
                return ImageFont.truetype(ordner + name, groesse)
            except OSError:
                pass
    return ImageFont.load_default(groesse)


foto = Image.open(ORDNER / r["foto_fertig"]).convert("RGB")
# Rechts das Foto (quadratisch, 630 × 630), links ein grünes Feld mit Titel.
foto = foto.resize((H, H), Image.LANCZOS)
logo = Image.open(ORDNER / "kaos-logo.png").convert("RGBA").resize((110, 110), Image.LANCZOS)
maske = Image.new("L", logo.size, 0)
ImageDraw.Draw(maske).ellipse((0, 0, *logo.size), fill=255)

for sp in ("de", "en", "es"):
    t = r[sp]
    bild = Image.new("RGB", (B, H), GRUEN)
    bild.paste(foto, (B - H, 0))
    kreis = Image.new("RGB", logo.size, "white")
    kreis.paste(logo, (0, 0), logo)
    bild.paste(kreis, (60, 60), maske)
    d = ImageDraw.Draw(bild)
    breite = B - H - 120

    def umbrechen(text, font):
        zeilen, zeile = [], ""
        for wort in text.split():
            probe = (zeile + " " + wort).strip()
            if zeile and d.textlength(probe, font=font) > breite:
                zeilen.append(zeile)
                zeile = wort
            else:
                zeile = probe
        return zeilen + [zeile]

    # Titel so groß wie möglich, aber jede Zeile muss ins grüne Feld passen.
    groesse = 60
    while groesse > 28 and any(d.textlength(z, font=schrift(groesse)) > breite for z in umbrechen(t["titel"], schrift(groesse))):
        groesse -= 2
    y = 215
    for z in umbrechen(t["titel"], schrift(groesse)):
        d.text((60, y), z, font=schrift(groesse), fill="white")
        y += int(groesse * 1.18)
    y += 12
    for z in umbrechen(t["untertitel"], schrift(26, fett=False)):
        d.text((60, y), z, font=schrift(26, fett=False), fill=(220, 235, 225))
        y += 34
    d.text((60, H - 80), r["website_url"].split("//")[1].strip("/"), font=schrift(30), fill=(255, 214, 120))
    bild.save(ORDNER / r["teilen"]["bild_" + sp], quality=85)
    print("Fertig:", r["teilen"]["bild_" + sp])
