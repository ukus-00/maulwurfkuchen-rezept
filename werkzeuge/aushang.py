"""Erzeugt aushang.pdf (A4) und aushang-a5.pdf (A5): ein Blatt mit QR-Code zum Ausdrucken neben dem Kuchen.

Aufruf im Hauptordner (nach bauen.py):  python3 werkzeuge/aushang.py
"""
import json
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, A5
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas

ORDNER = Path(__file__).resolve().parent.parent
r = json.loads((ORDNER / "rezept.json").read_text(encoding="utf-8"))
B, H = A4
gruen, rot = colors.HexColor("#1f5c3a"), colors.HexColor("#b3261e")

# Gleicher Aushang in zwei Größen: A4 und A5 (A5 ist A4 verkleinert, Faktor ca. 0,71).
for datei, format in [("aushang.pdf", A4), ("aushang-a5.pdf", A5)]:
    c = canvas.Canvas(str(ORDNER / datei), pagesize=format)
    c.setTitle("Aushang Maulwurfkuchen")
    c.scale(format[0] / B, format[1] / H)

    # Grüner Kopfbereich mit Logo
    c.setFillColor(gruen)
    c.rect(0, H - 95 * mm, B, 95 * mm, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.circle(B / 2, H - 32 * mm, 20 * mm, stroke=0, fill=1)
    c.drawImage(str(ORDNER / "kaos-logo.png"), B / 2 - 19 * mm, H - 51 * mm, 38 * mm, 38 * mm, mask="auto")
    c.setFont("Helvetica", 11)
    c.drawCentredString(B / 2, H - 61 * mm, "WEIHNACHTSFEIER IM KAOS BERLIN · KAOS CHRISTMAS PARTY")
    c.setFont("Helvetica-Bold", 32)
    c.drawCentredString(B / 2, H - 75 * mm, r["de"]["titel"])
    c.setFont("Helvetica-Oblique", 16)
    c.drawCentredString(B / 2, H - 83 * mm, r["en"]["titel"])
    c.setFont("Helvetica", 11)
    c.setFont("Helvetica-Bold", 12)
    c.drawCentredString(B / 2, H - 91 * mm, "Gebacken von Nico  ·  Baked by Nico")

    # Aufforderung
    c.setFillColor(rot)
    c.setFont("Helvetica-Bold", 30)
    c.drawCentredString(B / 2, H - 113 * mm, "Rezept & Zutaten?")
    c.setFont("Helvetica-BoldOblique", 20)
    c.drawCentredString(B / 2, H - 122 * mm, "Recipe & ingredients?")
    c.setFillColor(colors.black)
    c.setFont("Helvetica", 14)
    c.drawCentredString(B / 2, H - 131 * mm, "QR-Code mit dem Handy scannen  ·  Scan the QR code with your phone")

    # QR-Code mit Rahmen
    q = 90 * mm
    x, y = (B - q) / 2, H - 142 * mm - q
    c.setStrokeColor(rot)
    c.setLineWidth(3)
    c.roundRect(x - 5 * mm, y - 5 * mm, q + 10 * mm, q + 10 * mm, 6 * mm, stroke=1, fill=0)
    c.drawImage(str(ORDNER / "qr-code.png"), x, y, q, q)

    # Fußbereich
    c.setFont("Helvetica", 12)
    c.setFillColor(colors.HexColor("#444444"))
    c.drawCentredString(B / 2, y - 15 * mm, "Deutsch & English · Rezept auch als PDF / recipe also as PDF")
    c.setFont("Helvetica", 10)
    c.drawCentredString(B / 2, y - 22 * mm, r["website_url"])
    c.setFillColor(gruen)
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(B / 2, 14 * mm, "Frohe Weihnachten!  ·  Merry Christmas!")
    c.save()
print("Fertig: aushang.pdf, aushang-a5.pdf")
