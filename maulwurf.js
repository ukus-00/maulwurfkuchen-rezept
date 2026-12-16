// Rezept-Chatbot "Maulwurf" (Deutsch) / "Mole" (Englisch) / "Topo" (Spanisch).
// Ohne KI und ohne Server: Die Antworten kommen aus faq.json und rezept.json,
// die bauen.py als window.MAULWURF in index.html schreibt. Fragen verlassen das Gerät nicht.
(function () {
  var M = window.MAULWURF;
  if (!M) return;

  // Text vereinfachen: klein, ohne Umlaute/Akzente/Satzzeichen ("¿Cuánta?" -> "cuanta"), mit Leerzeichen am Rand,
  // damit Stichworte wie "el " nur als ganzes Wort passen.
  function norm(s, rand) {
    s = String(s).toLowerCase()
      .replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue").replace(/ß/g, "ss")
      .normalize("NFD").replace(/[\u0300-\u036f]/g, "")
      .replace(/[–—-]/g, " ").replace(/[^a-z0-9 ]+/g, " ").replace(/ +/g, " ");
    return rand ? " " + s.trim() + " " : s;
  }
  function zahlText(z, sp) {
    var s = String(Math.round(z * 100) / 100);
    return sp === "en" ? s : s.replace(".", ",");
  }
  function runden(z) {
    if (z >= 20) return Math.max(5, Math.round(z / 5) * 5);
    if (z >= 1) return Math.round(z * 2) / 2;
    return Math.max(0.25, Math.round(z * 4) / 4);
  }
  function skaliere(zeile, f, sp) {
    if (/prise|pinch|pizca/i.test(zeile)) return zeile; // eine Prise bleibt eine Prise
    return zeile.replace(/\d+(?:[.,]\d+)?/g, function (zahl) {
      return zahlText(runden(Number(zahl.replace(",", ".")) * f), sp);
    });
  }

  // Wörter einer Zutatenzeile, an denen man sie in einer Frage erkennt ("Zucker" -> "zuck").
  var ignorieren = {};
  M.woerter.ignorieren.forEach(function (w) { ignorieren[w] = true; });
  function stamm(w) { return w.length > 5 ? w.slice(0, -2) : w.length >= 4 ? w.slice(0, -1) : w; }
  function zutatenWoerter(zeile) {
    return norm(zeile).split(" ").filter(function (w) {
      return w.length >= 3 && !ignorieren[w] && !/^\d/.test(w) && ["g", "el", "tl", "tbsp", "tsp"].indexOf(w) === -1;
    }).map(stamm);
  }

  // Formgröße oder Faktor aus der Frage lesen.
  function faktor(f) {
    var m = f.match(/(\d+(?:[.,]\d+)?) ?(?:cm|zentimeter|centimetro|er )/);
    if (m) {
      var d = Number(m[1].replace(",", "."));
      if (d >= 10 && d <= 40) return { f: Math.pow(d / 26, 2), form: d };
    }
    m = f.match(/(\d+(?:[.,]\d+)?) ?(?:inch|inches|zoll|pulgada|in )/);
    if (m) {
      var cm = Number(m[1].replace(",", ".")) * 2.54;
      if (cm >= 10 && cm <= 40) return { f: Math.pow(cm / 26, 2), form: Math.round(cm) };
    }
    if (/ (halbe|halben|halber|haelfte|half|mitad|media receta) /.test(f)) return { f: 0.5, art: "halb" };
    if (/ (doppelte|doppelten|doppelt|verdoppeln|zweifache|double|twice|doble|duplicar) /.test(f)) return { f: 2, art: "doppelt" };
    if (/ (dreifache|dreifach|triple|triplicar) /.test(f)) return { f: 3, art: "mal" };
    return null;
  }

  function antworte(frage, sp) {
    var f = norm(frage, true), t = M.texte[sp];
    var gruppen = M.zutaten[sp];

    // 1. Welche Zutaten kommen in der Frage vor?
    var treffer = [];
    gruppen.forEach(function (g) {
      g.liste.forEach(function (z) {
        if (zutatenWoerter(z).some(function (w) { return f.indexOf(w) !== -1; })) treffer.push({ gruppe: g.gruppe, z: z });
      });
    });

    // 2. Umrechnen auf andere Formgröße / Menge.
    var k = faktor(f);
    if (k) {
      if (k.form === 26) return t.gleich;
      var fText = zahlText(Math.round(k.f * 100) / 100, sp);
      var was = k.form ? t.form.replace("{d}", k.form) : t[k.art].replace("{f}", fText);
      var kopf = t.umgerechnet.replace("{was}", was).replace("{f}", fText);
      var liste = treffer.length
        ? treffer.map(function (x) { return "- " + skaliere(x.z, k.f, sp); }).join("\n")
        : gruppen.map(function (g) {
            return g.gruppe + "\n" + g.liste.map(function (z) { return "- " + skaliere(z, k.f, sp); }).join("\n");
          }).join("\n\n");
      return kopf + "\n\n" + liste + "\n\n" + t.hinweis_umrechnung;
    }

    // 3. Passende Frage aus faq.json suchen (das längste passende Stichwort gewinnt).
    var beste = null, punkte = 0;
    M.faq.forEach(function (e) {
      var p = 0;
      e[sp].stichworte.forEach(function (s) {
        // Stichwort mit Leerzeichen am Ende ("el ") muss ein ganzes Wort sein, sonst reicht ein Wortteil.
        var n = norm(s), wort = n.trim();
        if (f.indexOf(/ $/.test(n) ? " " + wort + " " : wort) !== -1) p += wort.length;
      });
      if (p > punkte) { punkte = p; beste = e; }
    });

    // 4. Mengenfrage zu einer Zutat ("Wie viel Zucker?") geht vor, sonst die FAQ-Antwort.
    var mengenfrage = M.woerter["menge_" + sp].some(function (w) { return f.indexOf(w) !== -1; });
    if (treffer.length && (mengenfrage || !beste)) {
      return t.mengen + "\n" + treffer.map(function (x) { return "- " + x.z + " (" + x.gruppe + ")"; }).join("\n");
    }
    if (beste) return beste[sp].antwort;
    return null;
  }
  window.maulwurfAntwort = antworte; // für die Tests

  document.querySelectorAll(".chat").forEach(function (c) {
    var sp = c.dataset.sprache;
    c.hidden = false;
    var knopf = c.querySelector(".chat-knopf"), fenster = c.querySelector(".chat-fenster");
    var verlauf = c.querySelector(".chat-verlauf"), form = c.querySelector(".chat-form");
    var feld = form.querySelector("input"), vorschlaege = c.querySelector(".chat-vorschlaege");
    function auf(offen) {
      fenster.hidden = !offen; knopf.hidden = offen;
      knopf.setAttribute("aria-expanded", offen);
      if (offen) feld.focus(); else knopf.focus();
    }
    knopf.addEventListener("click", function () { auf(true); });
    c.querySelector(".chat-zu").addEventListener("click", function () { auf(false); });
    fenster.addEventListener("keydown", function (ev) { if (ev.key === "Escape") auf(false); });
    function blase(text, art) {
      var p = document.createElement("p");
      p.className = "chat-msg " + art; p.textContent = text;
      verlauf.appendChild(p);
      // Lange Antworten von oben zeigen: die Frage des Gastes bleibt sichtbar.
      var oben = art.indexOf("bot") === 0 && p.previousElementSibling ? p.previousElementSibling : p;
      verlauf.scrollTop = oben.offsetTop - 12;
    }
    function zaehle(pfad, titel) {
      if (window.goatcounter && window.goatcounter.count) {
        window.goatcounter.count({ path: pfad + "-" + sp, title: titel + " (" + sp.toUpperCase() + ")", event: true, no_session: true });
      }
    }
    function frage(text) {
      text = text.trim().slice(0, 300);
      if (!text) return;
      vorschlaege.hidden = true;
      blase(text, "gast");
      feld.value = "";
      var antwort = antworte(text, sp);
      // Nur die Anzahl wird gezählt, nie der Text der Frage.
      zaehle("chat-frage", "Chat-Frage");
      if (!antwort) zaehle("chat-unbeantwortet", "Chat ohne Antwort");
      blase(antwort || M.texte[sp].unbekannt, antwort ? "bot" : "bot fehler");
      if (!antwort) { verlauf.appendChild(vorschlaege); vorschlaege.hidden = false; verlauf.scrollTop = verlauf.scrollHeight; }
    }
    form.addEventListener("submit", function (ev) { ev.preventDefault(); frage(feld.value); });
    vorschlaege.querySelectorAll("button").forEach(function (b) {
      b.addEventListener("click", function () { frage(b.textContent); });
    });
  });
})();
