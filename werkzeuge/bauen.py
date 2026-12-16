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
def block(sp):
    t = r[sp]
    eck = "".join(f'<div class="eck"><span>{e(x["name"])}</span><strong>{e(x["wert"])}</strong></div>' for x in t["eckdaten"])
    zut = "".join(
        f'<h3>{e(g["gruppe"])}</h3><ul>' + "".join(f"<li>{e(z)}</li>" for z in g["liste"]) + "</ul>"
        for g in t["zutaten"]
    )
    sch = "".join(f"<li>{e(s)}</li>" for s in t["schritte"])
    datei, name = PDF[sp]
    teile = t["datenschutz"].replace(" Messages to Nico", "|Messages to Nico").replace(" Nachrichten an Nico", "|Nachrichten an Nico").split("|")
    ds = (f'<p class="klein">{e(teile[0])} <span class="nur-mit-db" hidden>{e(t["datenschutz_db"])}</span> '
          f'<span class="nur-mit-formular" hidden>{e(teile[1])}</span></p>') if gc else ""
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
    chat = f"""<div class="chat nur-mit-chat" hidden data-sprache="{sp}" data-denkt="{e(t["chat_denkt"])}" data-fehler="{e(t["chat_fehler"])}" data-zu-viele="{e(t["chat_zu_viele"])}">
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
</footer>
{chat}
</div>"""


zaehler = f'<script data-goatcounter="https://{e(gc)}.goatcounter.com/count" async src="https://gc.zgo.at/count.js"></script>' if gc else ""

gb_element = '<script src="nachrichten-schluessel.js"></script>\n<script src="supabase-einstellungen.js"></script>'

seite = f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(r["de"]["titel"])} · {e(r["en"]["titel"])}</title>
<link rel="stylesheet" href="style.css">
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
  <nav class="umschalter" aria-label="Sprache / Language">
    <button type="button" data-wahl="de">DE</button><button type="button" data-wahl="en">EN</button>
  </nav>
</div>
{block("de")}
{block("en")}
{gb_element}
<script>
// Sprachumschalter: zeigt Deutsch oder Englisch und merkt sich die Wahl.
(function () {{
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
        var d = Number(x.durchschnitt || 0).toLocaleString(el.dataset.lang === "de" ? "de-DE" : "en-GB", {{ minimumFractionDigits: 1, maximumFractionDigits: 1 }});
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
  // ---------- Rezept-Chatbot (Maulwurf / Mole) ----------
  // Nur aktiv, wenn in supabase-einstellungen.js MAULWURF_CHAT = true steht
  // und die Edge Function "maulwurf-chat" bei Supabase eingerichtet ist (werkzeuge/maulwurf-chat.md).
  if (DB && window.MAULWURF_CHAT === true) {{
    var chatUrl = window.SUPABASE_URL.replace(/\\/$/, "") + "/functions/v1/maulwurf-chat";
    document.querySelectorAll(".chat").forEach(function (c) {{
      c.hidden = false;
      var knopf = c.querySelector(".chat-knopf"), fenster = c.querySelector(".chat-fenster");
      var verlauf = c.querySelector(".chat-verlauf"), form = c.querySelector(".chat-form");
      var feld = form.querySelector("input"), senden = form.querySelector("button");
      var gespraech = [];
      function auf(offen) {{
        fenster.hidden = !offen; knopf.hidden = offen;
        knopf.setAttribute("aria-expanded", offen);
        if (offen) feld.focus(); else knopf.focus();
      }}
      knopf.addEventListener("click", function () {{ auf(true); }});
      c.querySelector(".chat-zu").addEventListener("click", function () {{ auf(false); }});
      fenster.addEventListener("keydown", function (ev) {{ if (ev.key === "Escape") auf(false); }});
      function blase(text, art) {{
        var p = document.createElement("p");
        p.className = "chat-msg " + art; p.textContent = text;
        verlauf.appendChild(p); verlauf.scrollTop = verlauf.scrollHeight;
        return p;
      }}
      function frage(text) {{
        text = text.trim();
        if (!text || senden.disabled) return;
        c.querySelector(".chat-vorschlaege").hidden = true;
        blase(text, "gast");
        gespraech.push({{ rolle: "user", text: text }});
        feld.value = ""; senden.disabled = true; feld.disabled = true;
        var warte = blase(c.dataset.denkt, "bot denkt");
        if (window.goatcounter && window.goatcounter.count) {{
          window.goatcounter.count({{ path: "chat-frage-" + c.dataset.sprache, title: "Chat-Frage (" + c.dataset.sprache.toUpperCase() + ")", event: true, no_session: true }});
        }}
        fetch(chatUrl, {{
          method: "POST",
          headers: {{ apikey: window.SUPABASE_KEY, "Content-Type": "application/json" }},
          body: JSON.stringify({{ sprache: c.dataset.sprache, nachrichten: gespraech.slice(-12) }})
        }}).then(function (r) {{
          if (r.status === 429) throw new Error("zu_viele");
          return r.json().then(function (j) {{ if (!r.ok || !j.antwort) throw new Error(j.fehler || r.status); return j.antwort; }});
        }}).then(function (antwort) {{
          warte.remove();
          blase(antwort, "bot");
          gespraech.push({{ rolle: "assistant", text: antwort }});
        }}).catch(function (fehler) {{
          warte.remove();
          gespraech.pop();
          blase(fehler.message === "zu_viele" ? c.dataset.zuViele : c.dataset.fehler, "bot fehler");
        }}).then(function () {{
          senden.disabled = false; feld.disabled = false; feld.focus();
        }});
      }}
      form.addEventListener("submit", function (ev) {{ ev.preventDefault(); frage(feld.value); }});
      c.querySelectorAll(".chat-vorschlaege button").forEach(function (b) {{
        b.addEventListener("click", function () {{ frage(b.textContent); }});
      }});
    }});
  }}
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
