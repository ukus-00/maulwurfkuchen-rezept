// Krümel-Jagd: kleines "Hau den Maulwurf"-Spiel mit gemeinsamer Bestenliste.
// Das Spiel läuft nur im Browser. Nur wer sich danach freiwillig einträgt,
// schickt Name und Punkte an Supabase (Tabelle "highscores", siehe werkzeuge/supabase-highscore.sql).
// Öffentlich gelesen wird nur die Funktion highscore_liste() (Name und Punkte der besten 5).
// Neue Einträge erscheinen dort erst, wenn Nico sie im Admin-Bereich freigegeben hat,
// und die Datenbank nimmt höchstens 100 Punkte an. So bringt ein gefälschter Eintrag nichts.
(function () {
  var URL_BASIS = (window.SUPABASE_URL || "").replace(/\/$/, "");
  var KEY = window.SUPABASE_KEY || "";
  var DB = URL_BASIS && KEY && URL_BASIS.indexOf("HIER") === -1 && KEY.indexOf("HIER") === -1;
  var MAX_PUNKTE = 100; // muss zu werkzeuge/supabase-highscore.sql passen

  function db(pfad, daten, prefer) {
    var kopf = { apikey: KEY, "Content-Type": "application/json" };
    if (prefer) kopf.Prefer = prefer;
    return fetch(URL_BASIS + "/rest/v1/" + pfad, { method: "POST", headers: kopf, body: JSON.stringify(daten || {}) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.status === 201 || r.status === 204 ? null : r.json(); });
  }
  function merke(k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  function lies(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }

  // ---------- Bestenliste (für beide Sprachen und die Krone neben dem Rezept) ----------
  var meinName = lies("spiel-name") || "";
  var liste = [];
  function zeigeListe() {
    document.querySelectorAll(".spiel-bereich").forEach(function (bereich) {
      var t = JSON.parse(bereich.querySelector(".spiel").dataset.texte);
      var ol = bereich.querySelector(".bestenliste");
      ol.textContent = "";
      if (!liste.length) {
        var leer = document.createElement("li"); leer.className = "leer"; leer.textContent = t.leer; ol.appendChild(leer);
      }
      liste.forEach(function (x, i) {
        var li = document.createElement("li"), name = document.createElement("span"), pkt = document.createElement("strong");
        name.textContent = x.name; pkt.textContent = t.zeile.replace("{n}", x.punkte);
        if (i === 0) li.className = "erster";
        if (meinName && x.name === meinName) li.classList.add("ich");
        li.appendChild(name); li.appendChild(pkt); ol.appendChild(li);
      });
    });
    document.querySelectorAll(".spiel-krone").forEach(function (k) {
      k.hidden = !liste.length;
      if (liste.length) k.firstElementChild.textContent = k.dataset.text.replace("{name}", liste[0].name).replace("{n}", liste[0].punkte);
    });
  }
  function ladeListe() {
    if (!DB) return Promise.resolve();
    return db("rpc/highscore_liste").then(function (rows) {
      liste = (rows || []).filter(function (x) { return x && x.name; });
      zeigeListe();
    }).catch(function () {});
  }

  // ---------- Das Spiel ----------
  function Spiel(karte) {
    var t = JSON.parse(karte.dataset.texte);
    var loecher = Array.prototype.slice.call(karte.querySelectorAll(".loch"));
    var zeitEl = karte.querySelector(".spiel-zeit"), punkteEl = karte.querySelector(".spiel-punkte");
    var ergebnis = karte.querySelector(".spiel-ergebnis"), start = karte.querySelector(".spiel-start");
    var rekordEl = karte.querySelector(".spiel-rekord"), form = karte.querySelector(".spiel-form");
    var feld = form.querySelector("input");
    var laeuft = false, punkte = 0, ende = 0, naechster = 0, uhr = null;

    function rekord() { return Number(lies("spiel-rekord")) || 0; }
    function zeigeRekord() {
      var r = rekord();
      rekordEl.hidden = !r;
      rekordEl.textContent = rekordEl.dataset.text.replace("{n}", r);
    }
    zeigeRekord();

    function versteck(loch) {
      clearTimeout(loch._weg);
      loch.classList.remove("oben", "bonus");
    }
    function zeigeWesen() {
      var frei = loecher.filter(function (l) { return !l.classList.contains("oben"); });
      if (!frei.length) return;
      var loch = frei[Math.floor(Math.random() * frei.length)];
      var verlauf = 1 - Math.max(0, ende - Date.now()) / (Number(karte.dataset.dauer) * 1000); // 0 am Anfang, 1 am Ende
      loch.classList.toggle("bonus", Math.random() < 0.12);
      loch.classList.add("oben");
      loch._weg = setTimeout(function () { versteck(loch); }, 1150 - verlauf * 500);
    }
    function treffer(loch) {
      if (!laeuft || !loch.classList.contains("oben")) return;
      var plus = loch.classList.contains("bonus") ? 3 : 1;
      versteck(loch);
      punkte += plus;
      punkteEl.textContent = punkte;
      // Kleine Krümel-Wolke und "+1" an der Trefferstelle
      var wolke = document.createElement("span");
      wolke.className = "kruemel"; wolke.setAttribute("aria-hidden", "true");
      wolke.innerHTML = "<i></i><i></i><i></i><i></i><i></i><b>+" + plus + "</b>";
      loch.appendChild(wolke);
      setTimeout(function () { wolke.remove(); }, 650);
    }
    function takt() {
      var rest = Math.max(0, ende - Date.now());
      zeitEl.textContent = Math.ceil(rest / 1000);
      if (rest <= 0) return schluss();
      if (Date.now() >= naechster) {
        var verlauf = 1 - rest / (Number(karte.dataset.dauer) * 1000);
        zeigeWesen();
        if (verlauf > 0.5 && Math.random() < 0.35) zeigeWesen(); // später manchmal zwei auf einmal
        naechster = Date.now() + 850 - verlauf * 400;
      }
    }
    function los() {
      laeuft = true; punkte = 0; punkteEl.textContent = "0";
      ende = Date.now() + Number(karte.dataset.dauer) * 1000; naechster = 0;
      ergebnis.textContent = ""; form.hidden = true; start.hidden = true;
      karte.classList.add("laeuft");
      takt();
      uhr = setInterval(takt, 50);
    }
    function schluss() {
      clearInterval(uhr); laeuft = false;
      loecher.forEach(versteck);
      karte.classList.remove("laeuft");
      zeitEl.textContent = "0";
      ergebnis.textContent = punkte === 1 ? t.ende_eins : t.ende.replace("{n}", punkte);
      if (punkte > rekord()) merke("spiel-rekord", punkte);
      zeigeRekord();
      start.textContent = t.nochmal; start.hidden = false;
      if (window.goatcounter && window.goatcounter.count) {
        window.goatcounter.count({ path: "spiel-gespielt", title: "Krümel-Jagd gespielt", event: true, no_session: true });
      }
      if (DB && punkte > 0) {
        form.hidden = false;
        form.querySelector(".gb-status").textContent = "";
        form.querySelector("button").disabled = false;
        feld.value = meinName;
        form.dataset.punkte = punkte;
      }
    }

    start.addEventListener("click", los);
    loecher.forEach(function (loch) {
      // pointerdown reagiert auf dem Handy sofort, ohne Verzögerung durch "click".
      loch.addEventListener("pointerdown", function (ev) { ev.preventDefault(); treffer(loch); });
      loch.addEventListener("click", function (ev) { if (ev.detail === 0) treffer(loch); });
    });
    // Mit der Tastatur spielen: Ziffern 1 bis 9 wie auf dem Ziffernblock (7 8 9 oben).
    document.addEventListener("keydown", function (ev) {
      if (!laeuft || karte.closest(".sprache").hidden || !/^[1-9]$/.test(ev.key)) return;
      var n = Number(ev.key), zeile = 2 - Math.floor((n - 1) / 3);
      treffer(loecher[zeile * 3 + (n - 1) % 3]);
    });

    form.addEventListener("submit", function (ev) {
      ev.preventDefault();
      var name = feld.value.trim().slice(0, 20), status = form.querySelector(".gb-status"), knopf = form.querySelector("button");
      var meine = Number(form.dataset.punkte);
      if (!name || !(meine >= 1 && meine <= MAX_PUNKTE)) return;
      knopf.disabled = true; status.textContent = "";
      db("highscores", { name: name, punkte: meine, sprache: /^(en|es)$/.test(document.documentElement.lang) ? document.documentElement.lang : "de" }, "return=minimal")
        .then(function () {
          meinName = name; merke("spiel-name", name);
          form.hidden = true;
          // Der Eintrag ist noch nicht freigegeben und steht deshalb noch nicht in der Liste.
          // Wir sagen trotzdem, ob die Punkte für Platz 1 reichen würden.
          return ladeListe().then(function () {
            var vorne = !liste.length || meine > Number(liste[0].punkte);
            ergebnis.textContent += " " + (vorne ? t.vorne : t.eingetragen);
          });
        })
        .catch(function () { status.textContent = t.fehler; knopf.disabled = false; });
    });
  }

  document.querySelectorAll(".spiel").forEach(Spiel);
  if (DB) {
    document.querySelectorAll(".bestenliste-karte").forEach(function (el) { el.hidden = false; });
    ladeListe();
  }
})();
