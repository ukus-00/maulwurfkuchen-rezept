"""Baut aus rezept.json die dreisprachige Website (index.html, en.html, es.html), die PDFs
(rezept.pdf auf Deutsch, recipe-en.pdf auf Englisch, receta-es.pdf auf Spanisch) und den QR-Code,
aus rechtliches.json die Datenschutzerklärung (datenschutz.html).

Aufruf im Hauptordner:  python3 werkzeuge/bauen.py
"""
import html
import json
import re
from pathlib import Path

import qrcode
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer
import math
import re

ORDNER = Path(__file__).resolve().parent.parent
r = json.loads((ORDNER / "rezept.json").read_text(encoding="utf-8"))
rl = json.loads((ORDNER / "rechtliches.json").read_text(encoding="utf-8"))
e = html.escape
# Sprachen der Website. Für jede Sprache gibt es in rezept.json, faq.json und rechtliches.json einen eigenen Block.
SPRACHEN = ("de", "en", "es")
# Eigene Seite je Sprache: gleicher Inhalt, startet aber in dieser Sprache und hat eine passende Vorschau beim Teilen.
SEITE = {"de": "", "en": "en.html", "es": "es.html"}
LOCALE = {"de": "de_DE", "en": "en_GB", "es": "es_ES"}
PDF = {"de": ("rezept.pdf", "Maulwurfkuchen-Rezept.pdf"), "en": ("recipe-en.pdf", "Mole-Cake-Recipe.pdf"),
       "es": ("receta-es.pdf", "Receta-Tarta-Topo.pdf")}
gc = r.get("goatcounter_code", "").strip()


# ---------- Portionsrechner und Einkaufsliste ----------
RECHNER = r["rechner"]
SPIEL_DAUER = 30  # Sekunden pro Runde der Krümel-Jagd
# Größe der Nachbacker-Karten (aus karte-*.svg, erzeugt mit werkzeuge/karte_bauen.py)
KARTEN = {name: re.search(r'viewBox="0 0 (\d+) (\d+)"', (ORDNER / f"karte-{name}.svg").read_text(encoding="utf-8")).groups()
          for name in ("dach", "iberien")}


def flaeche(f):
    return math.pi * (f["durchmesser"] / 2) ** 2 if "durchmesser" in f else f["breite"] * f["laenge"]


def form_name(f, sp):
    t = RECHNER[sp]
    if "durchmesser" in f:
        return t["springform"].format(d=f["durchmesser"])
    return t["blech" if f["id"] == "blech" else "eckig"].format(b=f["breite"], l=f["laenge"])


GRUND = flaeche(next(f for f in RECHNER["formen"] if f["id"] == RECHNER["standard"]))
MENGE = re.compile(r"(\d+(?:[.,]\d+)?)(?:–(\d+(?:[.,]\d+)?))?( +)([^\s()]+)?")


def mengen_html(text, sp):
    """Markiert Mengen in einer Zutat, damit der Portionsrechner sie umrechnen kann.
    Der sichtbare Text bleibt genau gleich."""
    woerter = {w: (eins, mehr, schritt) for eins, mehr, schritt in RECHNER[sp]["woerter"] for w in (eins, mehr)}
    teile, pos = [], 0
    for m in MENGE.finditer(text):
        von, bis, luecke, wort = m.groups()
        wort = wort or ""
        if wort in ("g", "ml"):
            art = "g"
        elif wort in woerter:
            art = str(woerter[wort][2])
        else:
            art = "0.5"
        zahl = lambda x: x.replace(",", ".")
        menge = f'<span class="menge" data-von="{zahl(von)}"' + (f' data-bis="{zahl(bis)}"' if bis else "") + f' data-art="{art}">{e(m.group(0)[:m.start(3) - m.start()])}</span>'
        if wort in woerter:
            eins, mehr, _ = woerter[wort]
            wort_html = f'<span class="wort" data-eins="{e(eins)}" data-mehr="{e(mehr)}">{e(wort)}</span>'
        else:
            wort_html = e(wort)
        teile += [e(text[pos:m.start()]), menge, luecke, wort_html]
        pos = m.end()
    return "".join(teile) + e(text[pos:])


def rechner_html(sp):
    t = RECHNER[sp]
    optionen = "".join(
        f'<option value="{f["id"]}" data-faktor="{flaeche(f) / GRUND:.4f}"{" selected" if f["id"] == RECHNER["standard"] else ""}>'
        f'{e(form_name(f, sp))}{" " + e(t["original"]) if f["id"] == RECHNER["standard"] else ""}</option>'
        for f in RECHNER["formen"]
    )
    mal = "".join(f'<button type="button" data-mal="{m}" aria-pressed="{"true" if m == 1 else "false"}">{m}×</button>' for m in RECHNER["mal"])
    return (f'<div class="rechner"><label>{e(t["form_label"])} <select class="form-wahl">{optionen}</select></label>'
            f'<div class="mal-wahl" role="group" aria-label="{e(t["mal_label"])}"><span>{e(t["mal_label"])}</span>{mal}</div>'
            f'<p class="stuecke" data-text="{e(t["stuecke"])}" data-basis="{RECHNER["stuecke"]}">{e(t["stuecke"].format(n=RECHNER["stuecke"]))}</p>'
            f'<p class="rechner-hinweis" hidden>{e(t["hinweis"])}</p></div>')


def einkauf_knoepfe(sp):
    t = RECHNER[sp]
    link = r["website_url"] + SEITE[sp]
    return (f'<p class="einkauf-tipp">{e(t["abhaken"])}</p>'
            f'<div class="einkauf-knoepfe"><a class="knopf whatsapp" href="https://wa.me/" target="_blank" rel="noopener" '
            f'data-titel="{e(t["liste_titel"].replace("{titel}", r[sp]["titel"]))}" data-rezept="{e(t["liste_rezept"])}" data-link="{e(link)}" '
            f'data-goatcounter-click="einkaufsliste-whatsapp-{sp}" data-goatcounter-title="Einkaufsliste WhatsApp ({sp.upper()})" data-goatcounter-no-session="1">{e(t["whatsapp"])}</a>'
            f'<button type="button" class="haken-weg">{e(t["zuruecksetzen"])}</button></div>')


# ---------- Vorschau beim Teilen (Open Graph / Twitter) ----------
def teilen_meta(sp):
    t, url = r["teilen"], r["website_url"]
    seite_url = url + SEITE[sp]
    titel, text, bild, alt = r[sp]["titel"], t[sp]["beschreibung"], url + t["bild_" + sp], t[sp]["bild_alt"]
    zeilen = [
        f'<meta name="description" content="{e(text)}">',
        f'<link rel="canonical" href="{seite_url}">',
        *(f'<link rel="alternate" hreflang="{x}" href="{url}{SEITE[x]}">' for x in SPRACHEN),
        f'<link rel="alternate" hreflang="x-default" href="{url}">',
        '<meta property="og:type" content="article">',
        f'<meta property="og:site_name" content="{e(url.split("//")[1].strip("/"))}">',
        f'<meta property="og:title" content="{e(titel)}">',
        f'<meta property="og:description" content="{e(text)}">',
        f'<meta property="og:url" content="{seite_url}">',
        f'<meta property="og:locale" content="{LOCALE[sp]}">',
        *(f'<meta property="og:locale:alternate" content="{LOCALE[x]}">' for x in SPRACHEN if x != sp),
        f'<meta property="og:image" content="{bild}">',
        '<meta property="og:image:type" content="image/jpeg">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{e(alt)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{e(titel)}">',
        f'<meta name="twitter:description" content="{e(text)}">',
        f'<meta name="twitter:image" content="{bild}">',
        f'<meta name="twitter:image:alt" content="{e(alt)}">',
    ]
    return "\n".join(zeilen)


# ---------- Versionsnummern gegen alte Dateien im Browser-Speicher ----------
# GitHub Pages erlaubt Browsern, CSS und JavaScript 10 Minuten lang aus dem eigenen Speicher zu nehmen.
# Nach einem Update passen dann neue und alte Dateien nicht zusammen. Deshalb bekommt jede eigene
# Datei einen kurzen Fingerabdruck ihres Inhalts angehängt ("nachbacker.js?v=1a2b3c4d"):
# Ändert sich die Datei, ändert sich die Adresse, und der Browser lädt sie neu.
def version(datei):
    import hashlib
    return hashlib.sha1((ORDNER / datei).read_bytes()).hexdigest()[:8]


def mit_versionen(html):
    def ersetze(m):
        datei = m.group(2)
        return f'{m.group(1)}="{datei}?v={version(datei)}"' if (ORDNER / datei).is_file() else m.group(0)
    return re.sub(r'(src|href)="([\w-]+\.(?:js|css|svg))"', ersetze, html)


# ---------- Website ----------
# Kleiner Maulwurf als Bild für den Chat (selbst gezeichnet, kein externes Bild nötig).
MAULWURF = ('<svg class="maulwurf" viewBox="0 0 64 64" aria-hidden="true">'
            '<ellipse cx="32" cy="38" rx="24" ry="20" fill="#4a3b33"/>'
            '<ellipse cx="32" cy="44" rx="13" ry="9" fill="#6b574b"/>'
            '<circle cx="23" cy="33" r="3" fill="#fff"/><circle cx="41" cy="33" r="3" fill="#fff"/>'
            '<circle cx="23.6" cy="33.6" r="1.6" fill="#111"/><circle cx="41.6" cy="33.6" r="1.6" fill="#111"/>'
            '<ellipse cx="32" cy="41" rx="5.5" ry="4" fill="#f29bb0"/>'
            '<path d="M14 54c-4 3-7 3-9 1M50 54c4 3 7 3 9 1" stroke="#f29bb0" stroke-width="3" fill="none" stroke-linecap="round"/>'
            '<path d="M18 20l-3-9 9 5zM46 20l3-9-9 5z" fill="#b3261e"/></svg>')
def spiel_html(sp):
    """Krümel-Jagd (Hau den Maulwurf) mit Bestenliste. Logik in spiel.js, Aussehen in spiel.css."""
    t, d = r[sp]["spiel"], SPIEL_DAUER
    js_texte = e(json.dumps({k: t[k] for k in ("ende", "ende_eins", "bestwert", "start", "nochmal", "vorne", "fehler", "eingetragen", "zeile", "leer")}, ensure_ascii=False))
    loecher = "".join(
        f'<button type="button" class="loch" aria-label="{e(t["loch"].format(n=n))}" tabindex="-1">'
        f'<span class="wesen">{MAULWURF}<span class="banane" aria-hidden="true">🍌</span></span><span class="huegel" aria-hidden="true"></span></button>'
        for n in range(1, 10)
    )
    return f"""<section class="spiel-bereich" id="spiel-{sp}" aria-labelledby="spiel-titel-{sp}">
    <div class="karte spiel" data-dauer="{d}" data-texte="{js_texte}">
      <h2 id="spiel-titel-{sp}">{e(t["titel"])}</h2>
      <p>{e(t["text"].format(s=d))}</p>
      <div class="spiel-anzeige"><span>{e(t["zeit"])}: <strong class="spiel-zeit">{d}</strong></span><span>{e(t["punkte"])}: <strong class="spiel-punkte">0</strong></span></div>
      <div class="spiel-feld">{loecher}</div>
      <p class="spiel-ergebnis" role="status"></p>
      <button type="button" class="knopf spiel-start">{e(t["start"])}</button>
      <p class="spiel-rekord" data-text="{e(t["bestwert"])}" hidden></p>
      <form class="spiel-form" hidden>
        <label>{e(t["name_label"])}<input name="name" required maxlength="20" autocomplete="nickname"></label>
        <button type="submit" class="knopf">{e(t["eintragen"])}</button>
        <p class="gb-status" role="status"></p>
      </form>
    </div>
    <aside class="karte bestenliste-karte nur-mit-db" hidden>
      <h2><span aria-hidden="true">🏆</span> {e(t["bestenliste"])}</h2>
      <p class="preis">{e(t["preis"])}</p>
      <ol class="bestenliste"><li class="leer">{e(t["leer"])}</li></ol>
      <p class="klein">{e(t["datenschutz"])} <a href="datenschutz.html">{e(rl[sp]["datenschutz_link"])}</a></p>
    </aside>
  </section>"""


def karte_html(sp):
    """Nachbacker-Karte: wer nachbackt, trägt seinen Ort ein. Logik in nachbacker.js, Aussehen in karte.css.
    Die Karten (karte-dach.svg, karte-iberien.svg) und die Ortsliste (staedte.json) liegen auf dieser Website,
    sie entstehen mit werkzeuge/karte_bauen.py. Es wird kein Kartendienst geladen."""
    t = r[sp]["karte"]
    # Deutschland, Österreich, Schweiz immer; Spanien und Portugal erst, wenn dort jemand gebacken hat.
    landkarten = "".join(
        f'<figure class="landkarte" data-karte="{name}"{"" if name == "dach" else " hidden"}>'
        f'<div class="karte-bild"><img src="karte-{name}.svg" alt="{e(t["karte_alt_" + name])}" width="{w}" height="{h}" loading="lazy">'
        f'<div class="punkte" aria-hidden="true"></div></div>'
        + ("" if name == "dach" else f'<figcaption>{e(t["karte_titel_" + name])}</figcaption>')
        + "</figure>"
        for name, (w, h) in KARTEN.items()
    )
    # Deutschland, Österreich, Schweiz immer; Spanien und Portugal erst, wenn dort jemand gebacken hat.
    landkarten = "".join(
        f'<figure class="landkarte" data-karte="{name}"{"" if name == "dach" else " hidden"}>'
        f'<div class="karte-bild"><img src="karte-{name}.svg" alt="{e(t["karte_alt_" + name])}" width="{w}" height="{h}" loading="lazy">'
        f'<div class="punkte" aria-hidden="true"></div></div>'
        + ("" if name == "dach" else f'<figcaption>{e(t["karte_titel_" + name])}</figcaption>')
        + "</figure>"
        for name, (w, h) in KARTEN.items()
    )
    js_texte = e(json.dumps({k: t[k] for k in ("unbekannt", "fehler", "danke", "schon", "zaehler", "zaehler_ein_ort", "leer", "punkt")}, ensure_ascii=False))
    return f"""<section class="karte nachbacker nur-mit-db" id="nachbacker-{sp}" aria-labelledby="nachbacker-titel-{sp}" hidden data-orte="staedte.json?v={version('staedte.json')}" data-texte="{js_texte}">
    <h2 id="nachbacker-titel-{sp}">{e(t["titel"])}</h2>
    <p>{e(t["text"])}</p>
    <div class="nachbacker-raster">
      <div class="landkarten">{landkarten}</div>
      <div class="nachbacker-seite">
        <p class="nachbacker-zahl" role="status">{e(t["leer"])}</p>
        <form class="nachbacker-form" autocomplete="off">
          <label>{e(t["label"])}<input name="stadt" required maxlength="80" list="staedte-{sp}" placeholder="{e(t["platzhalter"])}"></label>
          <datalist id="staedte-{sp}"></datalist>
          <button type="submit" class="knopf">{e(t["eintragen"])}</button>
          <p class="gb-status" role="status"></p>
        </form>
        <p class="danke nachbacker-danke" hidden></p>
        <div class="nachbacker-top" hidden><h3>{e(t["top"])}</h3><ol></ol></div>
        <div class="nachbacker-weitere" hidden><h3>{e(t["weitere"])}</h3><p></p></div>
        <details class="nachbacker-alle" hidden><summary>{e(t["alle"])}</summary><ul></ul></details>
        <p class="klein">{e(t["datenschutz"])} <a href="datenschutz.html">{e(rl[sp]["datenschutz_link"])}</a></p>
        <p class="klein quelle">{e(t["quelle"])}</p>
      </div>
    </div>
  </section>"""


def block(sp):
    t = r[sp]
    eck = "".join(f'<div class="eck"><span>{e(x["name"])}</span><strong>{e(x["wert"])}</strong></div>' for x in t["eckdaten"])
    zut = rechner_html(sp) + "".join(
        f'<h3>{e(g["gruppe"])}</h3><ul class="einkauf">'
        + "".join(f'<li><label><input type="checkbox" data-id="{gi}-{zi}"><span>{mengen_html(z, sp)}</span></label></li>'
                  for zi, z in enumerate(g["liste"])) + "</ul>"
        for gi, g in enumerate(t["zutaten"])
    ) + einkauf_knoepfe(sp)
    sch = "".join(f"<li>{e(s)}</li>" for s in t["schritte"])
    datei, name = PDF[sp]
    # Kurzer Datenschutz-Hinweis im Seitenfuß. Teile zu Supabase und Web3Forms erscheinen nur,
    # wenn der jeweilige Dienst eingerichtet ist (gleiche Logik wie die Funktionen selbst).
    ds = (f'<p class="klein datenschutz-kurz">{e(t["datenschutz"])} <span class="nur-mit-db" hidden>{e(t["datenschutz_db"])}</span> '
          f'<span class="nur-mit-formular" hidden>{e(t["datenschutz_formular"])}</span> '
          f'<a href="datenschutz.html">{e(rl[sp]["mehr_link"])}</a></p>') if gc else ""
    held = (f'<figure class="held"><img src="{r["foto_fertig"]}" alt="{e(t["foto_fertig_alt"])}" loading="lazy">'
            f'<figcaption>{e(t["foto_fertig_text"])}</figcaption></figure>') if r.get("foto_fertig") else ""
    bilder = "".join(
        f'<figure><img src="{f["datei"]}" alt="{e(f[sp])}" loading="lazy"><figcaption>{e(f[sp])}</figcaption></figure>'
        for f in r.get("fotos_schritte", [])
    )
    sterne = "".join(
        f'<button type="button" data-n="{n}" aria-label="{e(t["sterne_label"].format(n=n))}">★</button>' for n in range(1, 6)
    )
    gaestebuch = f"""<section class="karte nachricht nur-mit-formular" hidden>
    <h2>{e(t["gaestebuch_titel"])}</h2>
    <p>{e(t["gaestebuch_text"])}</p>
    <form class="gb-form" data-sendet="{e(t["gb_sendet"])}" data-fehler="{e(t["gb_fehler"])}">
      <input type="hidden" name="subject" value="Neue Nachricht zum Maulwurfkuchen ({sp.upper()})">
      <input type="checkbox" name="botcheck" class="honig" tabindex="-1" autocomplete="off">
      <label>{e(t["gb_name"])}<input name="name" required maxlength="60" autocomplete="name"></label>
      <label>{e(t["gb_nachricht"])}<textarea name="message" required maxlength="1000" rows="4"></textarea></label>
      <button type="submit" class="knopf">{e(t["gb_senden"])}</button>
      <p class="gb-status" role="status"></p>
    </form>
    <p class="danke gb-danke" hidden>{e(t["gb_danke"])}</p>
  </section>"""
    vorschlaege = "".join(f'<button type="button">{e(v)}</button>' for v in t["chat_beispiele"])
    chat = f"""<div class="chat" hidden data-sprache="{sp}">
  <button type="button" class="chat-knopf" aria-expanded="false" aria-controls="chat-{sp}">{MAULWURF}<span>{e(t["chat_knopf"])}</span></button>
  <section class="chat-fenster" id="chat-{sp}" hidden aria-label="{e(t["chat_name"])}">
    <div class="chat-kopf">{MAULWURF}<div><strong>{e(t["chat_name"])}</strong><span>{e(t["chat_rolle"])}</span></div>
      <button type="button" class="chat-zu" aria-label="{e(t["chat_schliessen"])}">×</button></div>
    <div class="chat-verlauf" aria-live="polite"><p class="chat-msg bot">{e(t["chat_hallo"])}</p></div>
    <div class="chat-vorschlaege">{vorschlaege}</div>
    <form class="chat-form">
      <input name="frage" required maxlength="500" autocomplete="off" placeholder="{e(t["chat_platzhalter"])}" aria-label="{e(t["chat_platzhalter"])}">
      <button type="submit" class="knopf">{e(t["chat_senden"])}</button>
    </form>
    <p class="chat-hinweis">{e(t["chat_hinweis"])}</p>
  </section>
</div>"""
    galerie = f'<section class="karte galerie-karte"><h2>{e(t["galerie_titel"])}</h2><div class="galerie">{bilder}</div></section>' if bilder else ""
    return f"""<div class="sprache" lang="{sp}" data-sprache="{sp}">
<header>
  <img class="logo" src="kaos-logo.png" alt="KAOS Berlin Logo" width="110" height="110">
  <p class="anlass">{e(t["anlass"])}</p>
  <h1>{e(t["titel"])}</h1>
  <p class="unter">{e(t["untertitel"])} 🎄</p>
  <div class="kopf-knoepfe">
    <a class="sprungmarke" href="#rezept-{sp}">{e(t["knopf_rezept"])} <span aria-hidden="true">↓</span></a>
    <a class="knopf" href="{datei}" download="{name}" data-goatcounter-click="pdf-download-{sp}" data-goatcounter-title="PDF ({sp.upper()})" data-goatcounter-no-session="1">{e(t["knopf_pdf"])}</a>
  </div>
</header>
<main>
  <div class="einstieg">
    {held}
    <div class="einstieg-text">
      <section class="baecker"><img src="nico.jpg" alt="{e(t["foto_alt"])}" width="96" height="96"><p>{e(t["gebacken_von"])} 👨‍🍳</p></section>
      <section class="eckdaten">{eck}</section>
    </div>
  </div>
  <section class="rezept" id="rezept-{sp}" aria-labelledby="rezept-titel-{sp}">
    <div class="rezept-kopf">
      <p class="kategorie">{e(t["rezept_kategorie"])}</p>
      <h2 class="rezept-titel" id="rezept-titel-{sp}">{e(t["titel"])}</h2>
      <div class="helfer">
        <button type="button" class="helfer-knopf drucken"><span aria-hidden="true">🖨️</span> {e(t["drucken"])}</button>
        <button type="button" class="helfer-knopf kochmodus" aria-pressed="false"><span aria-hidden="true">🔆</span> {e(t["kochmodus"])}</button>
      </div>
      <p class="spiel-krone" hidden data-text="{e(t["spiel"]["krone"])}"><span></span> <a href="#spiel-{sp}">{e(t["spiel"]["krone_link"])} <span aria-hidden="true">↓</span></a></p>
      <p class="kochmodus-info" role="status" data-an="{e(t["kochmodus_an"])}" data-fehlt="{e(t["kochmodus_fehlt"])}"></p>
    </div>
    <div class="rezept-raster">
      <section class="karte zutaten"><h2>{e(t["zutaten_titel"])}</h2>{zut}</section>
      <section class="zubereitung"><h2>{e(t["schritte_titel"])}</h2><ol class="schritte">{sch}</ol></section>
    </div>
  </section>
  {spiel_html(sp)}
  {galerie}
  {karte_html(sp)}
  <section class="karte bewertung">
    <h2>{e(t["bewertung_titel"])}</h2>
    <p>{e(t["bewertung_text"])}</p>
    <p class="schnitt nur-mit-db" hidden data-text="{e(t["schnitt"])}" data-eins="{e(t["schnitt_eins"])}" data-leer="{e(t["schnitt_leer"])}" data-lang="{sp}"></p>
    <div class="sterne" role="group" aria-label="{e(t["bewertung_titel"])}">{sterne}</div>
    <form class="bew-form" hidden data-fehler="{e(t["bewertung_fehler"])}">
      <label>{e(t["kommentar_label"])}<textarea name="kommentar" maxlength="300" rows="3"></textarea></label>
      <button type="submit" class="knopf">{e(t["bewertung_senden"])}</button>
      <p class="gb-status" role="status"></p>
    </form>
    <p class="danke" hidden>{e(t["bewertung_danke"])}</p>
  </section>
  {gaestebuch}
</main>
<footer>
  <p>{e(t["quelle_text"])} <a href="{e(r["quelle_url"])}">{e(r["quelle_name"])}</a>. {e(t["gruss"])}</p>
  {ds}
  <p class="rechtliches"><a href="datenschutz.html">{e(rl[sp]["datenschutz_link"])}</a></p>
</footer>
{chat}
</div>"""


# ---------- Rezeptdaten für Suchmaschinen (Schema.org Recipe) ----------
def rezept_schema():
    t, sc, url = r["de"], r.get("schema", {}), r["website_url"]
    daten = {
        "@context": "https://schema.org",
        "@type": "Recipe",
        "name": t["titel"],
        "description": t["untertitel"],
        "inLanguage": "de",
        "url": url,
        "author": {"@type": "Person", "name": "Nico"},
        "image": [url + r["foto_fertig"]] if r.get("foto_fertig") else [],
        **{k: sc[k] for k in ("prepTime", "cookTime", "totalTime", "recipeYield", "recipeCategory", "recipeCuisine", "keywords") if k in sc},
        "recipeIngredient": [z for g in t["zutaten"] for z in g["liste"]],
        "recipeInstructions": [{"@type": "HowToStep", "position": i, "text": s} for i, s in enumerate(t["schritte"], 1)],
    }
    # "</" darf im Skript-Block nicht vorkommen, sonst endet er zu früh.
    text = json.dumps(daten, ensure_ascii=False, indent=1).replace("</", "<\\/")
    return f'<script type="application/ld+json">\n{text}\n</script>'


sprach_knoepfe = "".join(f'<button type="button" data-wahl="{sp}">{sp.upper()}</button>' for sp in SPRACHEN)

zaehler = f'<script data-goatcounter="https://{e(gc)}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>' if gc else ""

gb_element = '<script src="nachrichten-schluessel.js"></script>\n<script src="supabase-einstellungen.js"></script>'

# Daten für den Maulwurf-Chat (faq.json + Zutaten), direkt in die Seite geschrieben.
faq = json.loads((ORDNER / "faq.json").read_text(encoding="utf-8"))
maulwurf_daten = json.dumps({
    "faq": faq["eintraege"], "texte": faq["texte"], "woerter": faq["woerter"],
    "zutaten": {sp: r[sp]["zutaten"] for sp in SPRACHEN},
}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
chat_element = f'<script>window.MAULWURF = {maulwurf_daten};</script>\n<script src="maulwurf.js"></script>'

seite = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{" · ".join(e(r[sp]["titel"]) for sp in SPRACHEN)}</title>
<meta name="theme-color" content="#FAF8F5">
<link rel="preload" href="schriften/playfair-display.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="schriften/inter.woff2" as="font" type="font/woff2" crossorigin>
{teilen_meta("de")}
<link rel="stylesheet" href="style.css">
<link rel="stylesheet" href="rechner.css">
<link rel="stylesheet" href="spiel.css">
<link rel="stylesheet" href="karte.css">
{rezept_schema()}
<script>
// Design (System / Hell / Dunkel) sofort setzen, damit die Seite nicht kurz hell aufblitzt.
try {{ var d = localStorage.getItem("design"); if (d === "light" || d === "dark") document.documentElement.dataset.theme = d; }} catch (e) {{}}
</script>
{zaehler}
</head>
<body>
<div class="leiste">
  <nav class="umschalter design" aria-label="Design / Theme">
    <button type="button" data-design="system" title="System" aria-label="Design: System">🖥️</button><button type="button" data-design="light" title="Hell / Light" aria-label="Design: Hell / Light">☀️</button><button type="button" data-design="dark" title="Dunkel / Dark" aria-label="Design: Dunkel / Dark">🌙</button>
  </nav>
  <nav class="umschalter" aria-label="Sprache / Language / Idioma">
    {sprach_knoepfe}
  </nav>
  <div class="umschalter streusel" hidden>
    <button type="button" aria-pressed="false" title="Schokostreusel an/aus · Chocolate sprinkles on/off" aria-label="Schokostreusel / Chocolate sprinkles">🍫</button>
  </div>
</div>
{"".join(block(sp) + chr(10) for sp in SPRACHEN)}{gb_element}
<script src="rechner.js"></script>
<script src="spiel.js"></script>
<script src="nachbacker.js"></script>
{chat_element}
<script>
// Sprachumschalter: zeigt Deutsch, Englisch oder Spanisch und merkt sich die Wahl.
(function () {{
  var SPRACHEN = {json.dumps(list(SPRACHEN))};
  function zeige(sp) {{
    document.querySelectorAll(".sprache").forEach(function (el) {{ el.hidden = el.dataset.sprache !== sp; }});
    document.querySelectorAll("[data-wahl]").forEach(function (b) {{ b.setAttribute("aria-pressed", b.dataset.wahl === sp); }});
    document.documentElement.lang = sp;
    try {{ localStorage.setItem("sprache", sp); }} catch (e) {{}}
  }}
  // Nachricht an Nico: nur anzeigen, wenn in nachrichten-schluessel.js ein Schlüssel steht.
  if (window.FORM_KEY && window.FORM_KEY.indexOf("HIER") === -1) {{
    document.querySelectorAll(".nur-mit-formular").forEach(function (el) {{ el.hidden = false; }});
  }}
  // Nachricht an Nico: per Web3Forms als E-Mail verschicken.
  document.querySelectorAll(".gb-form").forEach(function (f) {{
    f.addEventListener("submit", function (ev) {{
      ev.preventDefault();
      var status = f.querySelector(".gb-status"), knopf = f.querySelector("button");
      var daten = Object.fromEntries(new FormData(f));
      daten.access_key = window.FORM_KEY;
      daten.botcheck = f.querySelector(".honig").checked;
      knopf.disabled = true; status.textContent = f.dataset.sendet;
      fetch("https://api.web3forms.com/submit", {{
        method: "POST", headers: {{ "Content-Type": "application/json", Accept: "application/json" }}, body: JSON.stringify(daten)
      }}).then(function (r) {{ return r.json(); }}).then(function (j) {{
        if (!j.success) throw new Error(j.message);
        f.hidden = true; f.nextElementSibling.hidden = false;
      }}).catch(function () {{ status.textContent = f.dataset.fehler; knopf.disabled = false; }});
    }});
  }});
  // ---------- Sterne-Bewertung ----------
  // Ohne Datenbank: Klick zählt sofort anonym bei GoatCounter.
  // Mit Supabase (supabase-einstellungen.js ausgefüllt): Stern wählen, optional Kommentar, abschicken.
  var DB = window.SUPABASE_URL && window.SUPABASE_KEY && window.SUPABASE_URL.indexOf("HIER") === -1 && window.SUPABASE_KEY.indexOf("HIER") === -1;
  var gewaehlt = 0;
  function db(pfad, daten, prefer) {{
    var kopf = {{ apikey: window.SUPABASE_KEY, "Content-Type": "application/json" }};
    if (prefer) kopf.Prefer = prefer;
    return fetch(window.SUPABASE_URL.replace(/\\/$/, "") + "/rest/v1/" + pfad, {{ method: "POST", headers: kopf, body: JSON.stringify(daten || {{}}) }})
      .then(function (r) {{ if (!r.ok) throw new Error(r.status); return r.status === 201 || r.status === 204 ? null : r.json(); }});
  }}
  function zeigeSterne(n, fest) {{
    document.querySelectorAll(".sterne button").forEach(function (s) {{
      s.classList.toggle("an", Number(s.dataset.n) <= n);
      if (fest) s.disabled = true;
    }});
  }}
  function bewertet(n) {{
    zeigeSterne(n, true);
    document.querySelectorAll(".bewertung").forEach(function (b) {{
      b.querySelector(".bew-form").hidden = true;
      b.querySelector(".danke").hidden = false;
    }});
  }}
  function ladeSchnitt() {{
    if (!DB) return;
    db("rpc/bewertung_statistik").then(function (rows) {{
      var x = rows && rows[0] ? rows[0] : {{ anzahl: 0, durchschnitt: null }};
      var anzahl = Number(x.anzahl) || 0;
      document.querySelectorAll(".schnitt").forEach(function (el) {{
        var d = Number(x.durchschnitt || 0).toLocaleString({{ de: "de-DE", es: "es-ES" }}[el.dataset.lang] || "en-GB", {{ minimumFractionDigits: 1, maximumFractionDigits: 1 }});
        el.textContent = anzahl === 0 ? el.dataset.leer : (anzahl === 1 ? el.dataset.eins : el.dataset.text).replace("{{d}}", d).replace("{{n}}", anzahl);
      }});
    }}).catch(function () {{}});
  }}
  if (DB) {{
    document.querySelectorAll(".nur-mit-db").forEach(function (el) {{ el.hidden = false; }});
    ladeSchnitt();
  }}
  var alt = null;
  try {{ alt = Number(localStorage.getItem("bewertung")) || null; }} catch (e) {{}}
  if (alt) bewertet(alt);
  document.querySelectorAll(".sterne button").forEach(function (s) {{
    s.addEventListener("click", function () {{
      var n = Number(s.dataset.n);
      if (!DB) {{
        if (window.goatcounter && window.goatcounter.count) {{
          window.goatcounter.count({{ path: "bewertung-" + n + "-sterne", title: n + " Sterne", event: true, no_session: true }});
        }}
        try {{ localStorage.setItem("bewertung", n); }} catch (e) {{}}
        bewertet(n);
        return;
      }}
      gewaehlt = n;
      zeigeSterne(n, false);
      document.querySelectorAll(".bew-form").forEach(function (f) {{ f.hidden = false; }});
    }});
  }});
  document.querySelectorAll(".bew-form").forEach(function (f) {{
    f.addEventListener("submit", function (ev) {{
      ev.preventDefault();
      if (!gewaehlt) return;
      var knopf = f.querySelector("button"), status = f.querySelector(".gb-status");
      var kommentar = f.querySelector("textarea").value.trim();
      knopf.disabled = true; status.textContent = "";
      db("bewertungen", {{ sterne: gewaehlt, kommentar: kommentar || null, sprache: document.documentElement.lang }}, "return=minimal")
        .then(function () {{
          if (window.goatcounter && window.goatcounter.count) {{
            window.goatcounter.count({{ path: "bewertung-" + gewaehlt + "-sterne", title: gewaehlt + " Sterne", event: true, no_session: true }});
          }}
          try {{ localStorage.setItem("bewertung", gewaehlt); }} catch (e) {{}}
          bewertet(gewaehlt);
          ladeSchnitt();
        }})
        .catch(function () {{ status.textContent = f.dataset.fehler; knopf.disabled = false; }});
    }});
  }});
  document.querySelectorAll("[data-wahl]").forEach(function (b) {{
    b.addEventListener("click", function () {{ zeige(b.dataset.wahl); }});
  }});
  // ---------- Design-Umschalter ----------
  function design(d) {{
    if (d === "light" || d === "dark") document.documentElement.dataset.theme = d;
    else delete document.documentElement.dataset.theme;
    document.querySelectorAll("[data-design]").forEach(function (b) {{ b.setAttribute("aria-pressed", b.dataset.design === d); }});
    try {{ localStorage.setItem("design", d); }} catch (e) {{}}
  }}
  document.querySelectorAll("[data-design]").forEach(function (b) {{
    b.addEventListener("click", function () {{ design(b.dataset.design); }});
  }});
  var gemerktesDesign = "system";
  try {{ gemerktesDesign = localStorage.getItem("design") || "system"; }} catch (e) {{}}
  design(gemerktesDesign);
  var gemerkt = null;
  try {{ gemerkt = localStorage.getItem("sprache"); }} catch (e) {{}}
  // Browsersprache: Deutsch und Spanisch, alles andere auf Englisch.
  var browser = (navigator.language || "de").toLowerCase().slice(0, 2);
  if (SPRACHEN.indexOf(browser) === -1) browser = "en";
  if (SPRACHEN.indexOf(gemerkt) === -1) gemerkt = null;
  // en.html und es.html starten immer in ihrer Sprache (für geteilte Links).
  zeige(document.documentElement.dataset.start || gemerkt || browser);
}})();
</script>
<script src="kochhilfe.js"></script>
<script src="streusel.js"></script>
</body>
</html>
"""
seite = mit_versionen(seite)
(ORDNER / "index.html").write_text(seite, encoding="utf-8")

# ---------- Datenschutzerklärung ----------
def absatz(text, sp):
    """Ein Absatz aus rechtliches.json: Platzhalter einsetzen, Links klickbar machen."""
    a = rl["angaben"]
    fehlt = f'<mark>{e(rl[sp]["platzhalter"])}</mark>'
    name = e(a["name"]) if a["name"].strip() else fehlt
    mail = f'<a href="mailto:{e(a["email"])}">{e(a["email"])}</a>' if a["email"].strip() else fehlt
    t = re.sub(r"(https://[^\s,;)]+[^\s,;).])", r'<a href="\1">\1</a>', e(text))
    return "<p>" + ohne_umbruch(t).replace("{name}", name).replace("{email}", mail) + "</p>"


def ohne_umbruch(text):
    """Kein Zeilenumbruch direkt nach § oder zwischen "Art." und der Nummer."""
    return re.sub(r"(§|Art\.) ", "\\1\u00a0", text)


def rechtsseite(art):
    bloecke = ""
    for sp in SPRACHEN:
        t = rl[sp]
        abschnitte = "".join(
            f'<section class="karte"><h2>{ohne_umbruch(e(x["titel"]))}</h2>' + "".join(absatz(p, sp) for p in x["text"]) + "</section>"
            for x in t[art]["abschnitte"]
        )
        bloecke += f"""<div class="sprache" lang="{sp}" data-sprache="{sp}">
<header class="schmal">
  <p class="anlass"><a href="./">{e(t["zurueck"])}</a></p>
  <h1>{e(t[art]["titel"])}</h1>
</header>
<main class="text">
  {abschnitte}
  <p class="klein">{e(t["stand"])}</p>
</main>
<footer>
  <p class="rechtliches"><a href="./">{e(r[sp]["titel"])}</a> · <a href="datenschutz.html">{e(t["datenschutz_link"])}</a></p>
</footer>
</div>
"""
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{" · ".join(e(rl[sp][art]["titel"]) for sp in SPRACHEN)}</title>
<link rel="stylesheet" href="style.css">
<script>
try {{ var d = localStorage.getItem("design"); if (d === "light" || d === "dark") document.documentElement.dataset.theme = d; }} catch (e) {{}}
</script>
</head>
<body>
<div class="leiste">
  <nav class="umschalter" aria-label="Sprache / Language / Idioma">
    {sprach_knoepfe}
  </nav>
</div>
{bloecke}<script>
// Sprachumschalter wie auf der Rezeptseite, mit derselben gemerkten Wahl.
(function () {{
  var SPRACHEN = {json.dumps(list(SPRACHEN))};
  function zeige(sp) {{
    document.querySelectorAll(".sprache").forEach(function (el) {{ el.hidden = el.dataset.sprache !== sp; }});
    document.querySelectorAll("[data-wahl]").forEach(function (b) {{ b.setAttribute("aria-pressed", b.dataset.wahl === sp); }});
    document.documentElement.lang = sp;
    try {{ localStorage.setItem("sprache", sp); }} catch (e) {{}}
  }}
  document.querySelectorAll("[data-wahl]").forEach(function (b) {{
    b.addEventListener("click", function () {{ zeige(b.dataset.wahl); }});
  }});
  var gemerkt = null;
  try {{ gemerkt = localStorage.getItem("sprache"); }} catch (e) {{}}
  var browser = (navigator.language || "de").toLowerCase().slice(0, 2);
  if (SPRACHEN.indexOf(browser) === -1) browser = "en";
  if (SPRACHEN.indexOf(gemerkt) === -1) gemerkt = null;
  zeige(gemerkt || browser);
}})();
</script>
</body>
</html>
"""


(ORDNER / "datenschutz.html").write_text(mit_versionen(rechtsseite("datenschutz")), encoding="utf-8")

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

# ---------- Seiten für die anderen Sprachen (en.html, es.html) ----------
# Gleicher Inhalt wie index.html, aber mit Vorschau beim Teilen in der jeweiligen Sprache und Start in dieser Sprache.
for sp in SPRACHEN[1:]:
    andere = seite.replace('<html lang="de">', f'<html lang="{sp}" data-start="{sp}">', 1).replace(teilen_meta("de"), teilen_meta(sp), 1)
    (ORDNER / SEITE[sp]).write_text(andere, encoding="utf-8")

# ---------- QR-Code ----------
qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=20, border=4)
qr.add_data(r["website_url"])
qr.make(fit=True)
qr.make_image(fill_color="black", back_color="white").save(ORDNER / "qr-code.png")
print("Fertig: index.html, en.html, es.html, datenschutz.html, rezept.pdf, recipe-en.pdf, receta-es.pdf, qr-code.png")
