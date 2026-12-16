// Nachbacker-Karte: Wer den Kuchen nachbackt, trägt seinen Ort ein und erscheint als Punkt auf der Karte.
// Datenschutz: Die Karten (karte-dach.svg, karte-iberien.svg) und die Ortsliste (staedte.json) liegen auf dieser Website,
// es wird KEIN Kartendienst geladen. An Supabase geht nur der gewählte Ort und die Sprache
// (Tabelle "nachbacker", siehe werkzeuge/supabase-nachbacker.sql). Öffentlich gelesen wird
// nur die Funktion nachbacker_karte() (Ort und Anzahl).
(function () {
  var URL_BASIS = (window.SUPABASE_URL || "").replace(/\/$/, "");
  var KEY = window.SUPABASE_KEY || "";
  var DB = URL_BASIS && KEY && URL_BASIS.indexOf("HIER") === -1 && KEY.indexOf("HIER") === -1;
  var bereiche = Array.prototype.slice.call(document.querySelectorAll(".nachbacker"));
  if (!DB || !bereiche.length) return;

  function db(pfad, daten, prefer) {
    var kopf = { apikey: KEY, "Content-Type": "application/json" };
    if (prefer) kopf.Prefer = prefer;
    return fetch(URL_BASIS + "/rest/v1/" + pfad, { method: "POST", headers: kopf, body: JSON.stringify(daten || {}) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.status === 201 || r.status === 204 ? null : r.json(); });
  }
  function merke(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function lies(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  // Für den Vergleich beim Tippen: klein, ohne Akzente, ß = ss ("Gießen" findet auch "giessen").
  function einfach(s) {
    return String(s).toLowerCase().replace(/ß/g, "ss").normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/\s+/g, " ").trim();
  }
  function texte(bereich) { return JSON.parse(bereich.dataset.texte); }

  // ---------- Ortsliste ----------
  var ORTE = null;        // Name -> [Karte, x %, y %], z. B. ["dach", 61.2, 30.5]
  var WELT = {};          // Orte außerhalb der Karte
  var NAMEN = [];         // alle Namen in sinnvoller Reihenfolge (große Orte zuerst)
  var SUCHE = {};         // einfach(Name oder andere Schreibweise) -> Name
  function ladeOrte() {
    // Adresse mit Versionsnummer (siehe werkzeuge/bauen.py), damit nach einem Update die neue Liste kommt.
    return fetch(bereiche[0].dataset.orte || "staedte.json").then(function (r) { return r.json(); }).then(function (j) {
      ORTE = {};
      // Ältere Ortslisten kannten nur eine Karte ("karte" statt "karten").
      if (!j.karten) j.karten = { dach: j.karte || [] };
      Object.keys(j.karten).forEach(function (karte) {
        j.karten[karte].forEach(function (o) { ORTE[o[0]] = [karte, o[1], o[2]]; NAMEN.push(o[0]); SUCHE[einfach(o[0])] = o[0]; });
      });
      j.welt.forEach(function (n) { WELT[n] = true; NAMEN.push(n); if (!SUCHE[einfach(n)]) SUCHE[einfach(n)] = n; });
      Object.keys(j.andere || {}).forEach(function (a) { SUCHE[einfach(a)] = j.andere[a]; });
      // "Madrid" findet auch "Madrid (ES)", wenn es keinen gleichnamigen Ort in D-A-CH gibt.
      NAMEN.forEach(function (n) { var kurz = einfach(n.replace(/ \([A-Z]{2}\)$/, "")); if (!SUCHE[kurz]) SUCHE[kurz] = n; });
    });
  }
  function finde(eingabe) { return SUCHE[einfach(eingabe)] || null; }
  function vorschlaege(eingabe) {
    var q = einfach(eingabe);
    if (q.length < 2) return [];
    var vorne = [], drin = [];
    for (var i = 0; i < NAMEN.length && vorne.length < 8; i++) {
      var n = einfach(NAMEN[i]);
      if (n.indexOf(q) === 0) vorne.push(NAMEN[i]);
      else if (drin.length < 8 && n.indexOf(q) > 0) drin.push(NAMEN[i]);
    }
    var alt = finde(eingabe);
    var liste = (alt ? [alt] : []).concat(vorne, drin);
    return liste.filter(function (n, i) { return liste.indexOf(n) === i; }).slice(0, 8);
  }

  // ---------- Karte zeichnen ----------
  var eintraege = [];  // [{stadt, anzahl}] von Supabase
  function zeige() {
    var meins = lies("nachgebacken");
    var bekannt = eintraege.filter(function (x) { return x && (ORTE[x.stadt] || WELT[x.stadt]) && Number(x.anzahl) > 0; });
    var gesamt = bekannt.reduce(function (a, x) { return a + Number(x.anzahl); }, 0);
    var max = Math.max.apply(null, bekannt.map(function (x) { return Number(x.anzahl); }).concat([1]));
    bereiche.forEach(function (bereich) {
      var t = texte(bereich);
      var zahl = bereich.querySelector(".nachbacker-zahl");
      zahl.textContent = !bekannt.length ? t.leer
        : (bekannt.length === 1 ? t.zaehler_ein_ort : t.zaehler).replace("{n}", gesamt).replace("{s}", bekannt.length);

      var karten = {};
      bereich.querySelectorAll(".landkarte").forEach(function (fig) {
        karten[fig.dataset.karte] = fig;
        fig.querySelector(".punkte").textContent = "";
      });
      // Große Punkte zuerst, damit kleine darüber liegen und sichtbar bleiben.
      bekannt.filter(function (x) { return ORTE[x.stadt]; })
        .sort(function (a, b) { return b.anzahl - a.anzahl; })
        .forEach(function (x) {
          var p = document.createElement("span"), pos = ORTE[x.stadt], fig = karten[pos[0]];
          if (!fig) return;
          p.className = "punkt" + (x.stadt === meins ? " ich" : "");
          p.style.left = pos[1] + "%"; p.style.top = pos[2] + "%";
          p.style.setProperty("--g", (1 + 1.2 * Math.sqrt((Number(x.anzahl) - 1) / Math.max(max - 1, 1))).toFixed(2));
          p.title = t.punkt.replace("{stadt}", x.stadt).replace("{n}", x.anzahl);
          fig.querySelector(".punkte").appendChild(p);
        });
      // Weitere Karten (Spanien und Portugal) nur zeigen, wenn dort jemand gebacken hat.
      Object.keys(karten).forEach(function (name) {
        if (name !== "dach") karten[name].hidden = !karten[name].querySelector(".punkt");
      });

      var top = bereich.querySelector(".nachbacker-top"), ol = top.querySelector("ol");
      ol.textContent = "";
      bekannt.slice().sort(function (a, b) { return b.anzahl - a.anzahl || (a.stadt < b.stadt ? -1 : 1); }).slice(0, 5).forEach(function (x) {
        var li = document.createElement("li"), n = document.createElement("span"), z = document.createElement("strong");
        n.textContent = x.stadt; z.textContent = x.anzahl + "×";
        if (x.stadt === meins) li.className = "ich";
        li.appendChild(n); li.appendChild(z); ol.appendChild(li);
      });
      top.hidden = !bekannt.length;

      var weitere = bekannt.filter(function (x) { return WELT[x.stadt]; });
      var wBox = bereich.querySelector(".nachbacker-weitere");
      wBox.querySelector("p").textContent = weitere.map(function (x) { return x.stadt + (x.anzahl > 1 ? " (" + x.anzahl + "×)" : ""); }).join(", ");
      wBox.hidden = !weitere.length;

      var alle = bereich.querySelector(".nachbacker-alle"), ul = alle.querySelector("ul");
      ul.textContent = "";
      bekannt.slice().sort(function (a, b) { return a.stadt.localeCompare(b.stadt, "de"); }).forEach(function (x) {
        var li = document.createElement("li");
        li.textContent = t.punkt.replace("{stadt}", x.stadt).replace("{n}", x.anzahl);
        ul.appendChild(li);
      });
      alle.hidden = bekannt.length <= 5;
    });
  }
  function holeEintraege() {
    return db("rpc/nachbacker_karte").then(function (rows) {
      eintraege = (rows || []).filter(function (x) { return x && typeof x.stadt === "string"; });
    }).catch(function () { eintraege = []; });
  }
  function ladeEintraege() { return holeEintraege().then(zeige); }

  function eingetragen(stadt, neu) {
    bereiche.forEach(function (bereich) {
      var t = texte(bereich), danke = bereich.querySelector(".nachbacker-danke");
      bereich.querySelector(".nachbacker-form").hidden = true;
      danke.textContent = (neu ? t.danke : t.schon).replace("{stadt}", stadt);
      danke.hidden = false;
    });
  }

  // ---------- Formular ----------
  bereiche.forEach(function (bereich) {
    var t = texte(bereich), form = bereich.querySelector(".nachbacker-form");
    var feld = form.querySelector("input"), liste = form.querySelector("datalist");
    var status = form.querySelector(".gb-status"), knopf = form.querySelector("button");
    feld.addEventListener("input", function () {
      status.textContent = "";
      if (!ORTE) return;
      liste.textContent = "";
      vorschlaege(feld.value).forEach(function (n) {
        var o = document.createElement("option"); o.value = n; liste.appendChild(o);
      });
    });
    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      if (!ORTE) return;
      var stadt = finde(feld.value);
      if (!stadt) { status.textContent = t.unbekannt; return; }
      knopf.disabled = true; status.textContent = "";
      db("nachbacker", { stadt: stadt, sprache: /^(en|es)$/.test(document.documentElement.lang) ? document.documentElement.lang : "de" }, "return=minimal")
        .then(function () {
          merke("nachgebacken", stadt);
          eingetragen(stadt, true);
          return ladeEintraege();
        })
        .catch(function () { status.textContent = t.fehler; knopf.disabled = false; });
    });
  });

  var schon = lies("nachgebacken");
  if (schon) eingetragen(schon, false);
  // Ortsliste und Einträge gleichzeitig laden, gezeichnet wird, wenn beides da ist.
  Promise.all([ladeOrte(), holeEintraege()]).then(zeige).catch(function () {});
})();
