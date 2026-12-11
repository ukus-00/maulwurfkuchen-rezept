"""Baut aus rezept.json die zweisprachige Website (index.html), die PDFs
(rezept.pdf auf Deutsch, recipe-en.pdf auf Englisch) und den QR-Code.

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
PDF = {"de": ("rezept.pdf", "Maulwurfkuchen-Rezept.pdf"), "en": ("recipe-en.pdf", "Mole-Cake-Recipe.pdf")}
gc = r.get("goatcounter_code", "").strip()
cusdis = r.get("cusdis_app_id", "").strip()
CUSDIS_LOCALE = {
    "de": {"powered_by": "Gästebuch mit Cusdis", "post_comment": "Nachricht senden", "loading": "Lädt …",
           "email": "E-Mail (optional, wird nicht angezeigt)", "nickname": "Dein Name", "reply_placeholder": "Deine Nachricht …",
           "reply_btn": "Antworten", "sending": "Wird gesendet …", "mod_badge": "Nico",
           "content_is_required": "Bitte schreib eine Nachricht", "nickname_is_required": "Bitte gib einen Namen an",
           "comment_has_been_sent": "Danke! Deine Nachricht erscheint, sobald Nico sie freigegeben hat."},
    "en": {"powered_by": "Guestbook by Cusdis", "post_comment": "Send message", "loading": "Loading …",
           "email": "Email (optional, not shown)", "nickname": "Your name", "reply_placeholder": "Your message …",
           "reply_btn": "Reply", "sending": "Sending …", "mod_badge": "Nico",
           "content_is_required": "Please write a message", "nickname_is_required": "Please enter a name",
           "comment_has_been_sent": "Thanks! Your message will appear once Nico has approved it."},
}


# ---------- Website ----------
def block(sp):
    t = r[sp]
    eck = "".join(f'<div class="eck"><span>{e(x["name"])}</span><strong>{e(x["wert"])}</strong></div>' for x in t["eckdaten"])
    zut = "".join(
        f'<h3>{e(g["gruppe"])}</h3><ul>' + "".join(f"<li>{e(z)}</li>" for z in g["liste"]) + "</ul>"
        for g in t["zutaten"]
    )
    sch = "".join(f"<li>{e(s)}</li>" for s in t["schritte"])
    datei, name = PDF[sp]
    ds_text = t["datenschutz"] if cusdis else t["datenschutz"].split(" Das Gästebuch")[0].split(" The guestbook")[0]
    ds = f'<p class="klein">{e(ds_text)}</p>' if gc else ""
    held = (f'<figure class="held"><img src="{r["foto_fertig"]}" alt="{e(t["foto_fertig_alt"])}" loading="lazy">'
            f'<figcaption>{e(t["foto_fertig_text"])}</figcaption></figure>') if r.get("foto_fertig") else ""
    bilder = "".join(
        f'<figure><img src="{f["datei"]}" alt="{e(f[sp])}" loading="lazy"><figcaption>{e(f[sp])}</figcaption></figure>'
        for f in r.get("fotos_schritte", [])
    )
    sterne = "".join(
        f'<button type="button" data-n="{n}" aria-label="{e(t["sterne_label"].format(n=n))}">★</button>' for n in range(1, 6)
    )
    gaestebuch = (f'<section class="karte"><h2>{e(t["gaestebuch_titel"])}</h2><p>{e(t["gaestebuch_text"])}</p>'
                  f'<div class="gb-platz"></div></section>') if cusdis else ""
    galerie = f'<section class="karte"><h2>{e(t["galerie_titel"])}</h2><div class="galerie">{bilder}</div></section>' if bilder else ""
    return f"""<div class="sprache" lang="{sp}" data-sprache="{sp}">
<header>
  <img class="logo" src="kaos-logo.png" alt="KAOS Berlin Logo" width="110" height="110">
  <p class="anlass">{e(t["anlass"])}</p>
  <h1>{e(t["titel"])}</h1>
  <p class="unter">{e(t["untertitel"])} 🎄</p>
  <a class="knopf" href="{datei}" download="{name}" data-goatcounter-click="pdf-download-{sp}" data-goatcounter-title="PDF ({sp.upper()})" data-goatcounter-no-session="1">{e(t["knopf_pdf"])}</a>
</header>
<main>
  <div class="oben">
    <div class="links">
      {held}
      <section class="baecker"><img src="nico.jpg" alt="{e(t["foto_alt"])}" width="96" height="96"><p>{e(t["gebacken_von"])} 👨‍🍳</p></section>
    </div>
    <div class="rechts">
      <section class="eckdaten">{eck}</section>
      <section class="karte"><h2>{e(t["zutaten_titel"])}</h2>{zut}</section>
    </div>
  </div>
  <section class="karte"><h2>{e(t["schritte_titel"])}</h2><ol class="schritte">{sch}</ol></section>
  {galerie}
  <section class="karte bewertung">
    <h2>{e(t["bewertung_titel"])}</h2>
    <p>{e(t["bewertung_text"])}</p>
    <div class="sterne" role="group" aria-label="{e(t["bewertung_titel"])}">{sterne}</div>
    <p class="danke" hidden>{e(t["bewertung_danke"])}</p>
  </section>
  {gaestebuch}
</main>
<footer>
  <p>{e(t["quelle_text"])} <a href="{e(r["quelle_url"])}">{e(r["quelle_name"])}</a>. {e(t["gruss"])}</p>
  {ds}
</footer>
</div>"""


zaehler = f'<script data-goatcounter="https://{e(gc)}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>' if gc else ""

gb_element = (
    f'<div id="cusdis_thread" data-host="https://cusdis.com" data-app-id="{e(cusdis)}" data-page-id="maulwurfkuchen" '
    f'data-page-url="{e(r["website_url"])}" data-page-title="{e(r["de"]["titel"])}" data-theme="light"></div>\n'
    f'<script>window.CUSDIS_PREVENT_INITIAL_RENDER = true; window.GB_SPRACHEN = {json.dumps(CUSDIS_LOCALE, ensure_ascii=False)};</script>\n'
    f'<script async src="https://cusdis.com/js/cusdis.es.js"></script>'
) if cusdis else ""

seite = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(r["de"]["titel"])} · {e(r["en"]["titel"])}</title>
<link rel="stylesheet" href="style.css">
{zaehler}
</head>
<body>
<nav class="umschalter" aria-label="Sprache / Language">
  <button type="button" data-wahl="de">DE</button><button type="button" data-wahl="en">EN</button>
</nav>
{block("de")}
{block("en")}
{gb_element}
<script>
// Sprachumschalter: zeigt Deutsch oder Englisch und merkt sich die Wahl.
(function () {{
  function zeige(sp) {{
    document.querySelectorAll(".sprache").forEach(function (el) {{ el.hidden = el.dataset.sprache !== sp; }});
    document.querySelectorAll(".umschalter button").forEach(function (b) {{ b.setAttribute("aria-pressed", b.dataset.wahl === sp); }});
    document.documentElement.lang = sp;
    try {{ localStorage.setItem("sprache", sp); }} catch (e) {{}}
    aktuell = sp;
    gaestebuch();
  }}
  var aktuell = "de";
  // Gästebuch: das eine Cusdis-Feld in die sichtbare Sprache verschieben und in dieser Sprache anzeigen.
  function gaestebuch() {{
    var gb = document.getElementById("cusdis_thread");
    var platz = document.querySelector('.sprache[data-sprache="' + aktuell + '"] .gb-platz');
    if (!gb || !platz) return;
    platz.appendChild(gb);
    if (window.CUSDIS && window.CUSDIS.renderTo) {{
      window.CUSDIS_LOCALE = window.GB_SPRACHEN[aktuell];
      window.CUSDIS.renderTo(gb);
    }}
  }}
  var cs = document.querySelector('script[src*="cusdis.es.js"]');
  if (cs) cs.addEventListener("load", gaestebuch);
  // Sterne-Bewertung: anonym an GoatCounter senden, nur einmal pro Gerät.
  function bewertet(n) {{
    document.querySelectorAll(".bewertung").forEach(function (b) {{
      b.querySelectorAll(".sterne button").forEach(function (s) {{
        s.classList.toggle("an", Number(s.dataset.n) <= n);
        s.disabled = true;
      }});
      b.querySelector(".danke").hidden = false;
    }});
  }}
  var alt = null;
  try {{ alt = Number(localStorage.getItem("bewertung")) || null; }} catch (e) {{}}
  if (alt) bewertet(alt);
  document.querySelectorAll(".sterne button").forEach(function (s) {{
    s.addEventListener("click", function () {{
      var n = Number(s.dataset.n);
      if (window.goatcounter && window.goatcounter.count) {{
        window.goatcounter.count({{ path: "bewertung-" + n + "-sterne", title: n + " Sterne", event: true, no_session: true }});
      }}
      try {{ localStorage.setItem("bewertung", n); }} catch (e) {{}}
      bewertet(n);
    }});
  }});
  document.querySelectorAll(".umschalter button").forEach(function (b) {{
    b.addEventListener("click", function () {{ zeige(b.dataset.wahl); }});
  }});
  var gemerkt = null;
  try {{ gemerkt = localStorage.getItem("sprache"); }} catch (e) {{}}
  var browser = (navigator.language || "de").toLowerCase().indexOf("de") === 0 ? "de" : "en";
  zeige(gemerkt || browser);
}})();
</script>
</body>
</html>
"""
(ORDNER / "index.html").write_text(seite, encoding="utf-8")

# ---------- PDFs ----------
rot = colors.HexColor("#b3261e")
st_titel = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=22, leading=26, textColor=rot)
st_unter = ParagraphStyle("u", fontName="Helvetica", fontSize=11, leading=15, textColor=colors.HexColor("#555555"))
st_h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=15, leading=19, spaceBefore=12, spaceAfter=6, textColor=rot)
st_h3 = ParagraphStyle("h3", fontName="Helvetica-Bold", fontSize=11.5, leading=15, spaceBefore=6, spaceAfter=2)
st_text = ParagraphStyle("p", fontName="Helvetica", fontSize=10.5, leading=14.5)

for sp, (datei, _) in PDF.items():
    t = r[sp]
    logo = Image(str(ORDNER / "kaos-logo.png"), width=28 * mm, height=28 * mm)
    logo.hAlign = "LEFT"
    inhalt = [logo, Paragraph(e(t["titel"]), st_titel), Spacer(1, 3 * mm),
              Paragraph(e(t["untertitel"]), st_unter), Paragraph(f'<b>{e(t["gebacken_von"])}</b>', st_unter), Paragraph(e(t["anlass"]), st_unter)]
    if t["eckdaten"]:
        inhalt += [Spacer(1, 3 * mm), Paragraph(" · ".join(f'<b>{e(x["name"])}:</b> {e(x["wert"])}' for x in t["eckdaten"]), st_text)]
    inhalt.append(Paragraph(e(t["zutaten_titel"]), st_h2))
    for g in t["zutaten"]:
        inhalt.append(Paragraph(e(g["gruppe"]), st_h3))
        inhalt.append(ListFlowable([ListItem(Paragraph(e(z), st_text), leftIndent=12) for z in g["liste"]], bulletType="bullet", start="•", leftIndent=12))
    inhalt.append(Paragraph(e(t["schritte_titel"]), st_h2))
    inhalt.append(ListFlowable([ListItem(Paragraph(e(s), st_text), leftIndent=16) for s in t["schritte"]], bulletType="1", leftIndent=16, spaceBefore=2))
    inhalt += [Spacer(1, 8 * mm), Paragraph(f'{e(t["quelle_text"])} {e(r["quelle_name"])}: {e(r["quelle_url"])}', st_unter)]
    SimpleDocTemplate(str(ORDNER / datei), pagesize=A4, title=t["titel"],
                      leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm, bottomMargin=18 * mm).build(inhalt)

# ---------- QR-Code ----------
qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=20, border=4)
qr.add_data(r["website_url"])
qr.make(fit=True)
qr.make_image(fill_color="black", back_color="white").save(ORDNER / "qr-code.png")
print("Fertig: index.html, rezept.pdf, recipe-en.pdf, qr-code.png")
