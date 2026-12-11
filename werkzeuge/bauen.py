"""Baut aus rezept.json die Website (index.html), das PDF (rezept.pdf) und den QR-Code.

Aufruf im Hauptordner:  python3 werkzeuge/bauen.py
"""
import html
import json
from pathlib import Path

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

ORDNER = Path(__file__).resolve().parent.parent
r = json.loads((ORDNER / "rezept.json").read_text(encoding="utf-8"))
e = html.escape

# ---------- Website ----------
eckdaten = "".join(
    f'<div class="eck"><span>{e(x["name"])}</span><strong>{e(x["wert"])}</strong></div>'
    for x in r["eckdaten"]
)
zutaten = "".join(
    f'<h3>{e(g["gruppe"])}</h3><ul>' + "".join(f"<li>{e(z)}</li>" for z in g["liste"]) + "</ul>"
    for g in r["zutaten"]
)
schritte = "".join(f"<li>{e(s)}</li>" for s in r["schritte"])
gc = r.get("goatcounter_code", "").strip()
zaehler = (
    f'<script data-goatcounter="https://{e(gc)}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>'
    if gc else ""
)
datenschutz = (
    "<p class=\"klein\">Datenschutz: Diese Seite zählt Besuche und PDF-Downloads anonym mit GoatCounter. "
    "Es werden keine Cookies gesetzt und keine persönlichen Daten gespeichert.</p>"
    if gc else ""
)

seite = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(r["titel"])} · KAOS Weihnachtsfeier</title>
<link rel="stylesheet" href="style.css">
{zaehler}
</head>
<body>
<header>
  <img class="logo" src="kaos-logo.png" alt="KAOS Berlin Logo" width="110" height="110">
  <p class="anlass">{e(r["anlass"])}</p>
  <h1>{e(r["titel"])}</h1>
  <p class="unter">{e(r["untertitel"])} 🎄</p>
  <a class="knopf" href="rezept.pdf" download="Maulwurfkuchen-Rezept.pdf" data-goatcounter-click="pdf-download" data-goatcounter-title="PDF heruntergeladen">Rezept als PDF herunterladen</a>
</header>
<main>
  {f'<section class="eckdaten">{eckdaten}</section>' if eckdaten else ''}
  <section class="karte">
    <h2>Zutaten</h2>
    {zutaten}
  </section>
  <section class="karte">
    <h2>Zubereitung</h2>
    <ol class="schritte">{schritte}</ol>
  </section>
</main>
<footer>
  <p>Rezept nach <a href="{e(r["quelle_url"])}">{e(r["quelle_name"])}</a>. Frohe Weihnachten!</p>
  {datenschutz}
</footer>
</body>
</html>
"""
(ORDNER / "index.html").write_text(seite, encoding="utf-8")

# ---------- PDF ----------
rot = colors.HexColor("#b3261e")
st_titel = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=rot)
st_unter = ParagraphStyle("u", fontName="Helvetica", fontSize=11, leading=15, textColor=colors.HexColor("#555555"))
st_h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=15, leading=19, spaceBefore=12, spaceAfter=6, textColor=rot)
st_h3 = ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=11.5, leading=15, spaceBefore=6, spaceAfter=2)
st_text = ParagraphStyle("p", fontName="Helvetica", fontSize=10.5, leading=14.5)

logo = Image(str(ORDNER / "kaos-logo.png"), width=28 * mm, height=28 * mm)
logo.hAlign = "LEFT"
inhalt = [
    logo,
    Paragraph(e(r["titel"]), st_titel),
    Spacer(1, 3 * mm),
    Paragraph(e(r["untertitel"]), st_unter),
    Paragraph(e(r["anlass"]), st_unter),
]
if r["eckdaten"]:
    inhalt += [Spacer(1, 3 * mm), Paragraph(" · ".join(f'<b>{e(x["name"])}:</b> {e(x["wert"])}' for x in r["eckdaten"]), st_text)]
inhalt.append(Paragraph("Zutaten", st_h2))
for g in r["zutaten"]:
    inhalt.append(Paragraph(e(g["gruppe"]), st_h3))
    inhalt.append(ListFlowable([ListItem(Paragraph(e(z), st_text), leftIndent=12) for z in g["liste"]], bulletType="bullet", start="•", leftIndent=12))
inhalt.append(Paragraph("Zubereitung", st_h2))
inhalt.append(ListFlowable([ListItem(Paragraph(e(s), st_text), leftIndent=16) for s in r["schritte"]], bulletType="1", leftIndent=16, spaceBefore=2))
inhalt += [Spacer(1, 8 * mm), Paragraph(f'Rezept nach {e(r["quelle_name"])}: {e(r["quelle_url"])}', st_unter)]

SimpleDocTemplate(
    str(ORDNER / "rezept.pdf"), pagesize=A4, title=r["titel"],
    leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm,
).build(inhalt)

# ---------- QR-Code ----------
qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=20, border=4)
qr.add_data(r["website_url"])
qr.make(fit=True)
qr.make_image(fill_color="black", back_color="white").save(ORDNER / "qr-code.png")
print("Fertig: index.html, rezept.pdf, qr-code.png")
