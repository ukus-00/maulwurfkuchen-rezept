// Schneefall-Modus: Zur Weihnachtszeit rieseln Schokostreusel über die Seite.
// - Nur vom 1. Dezember bis 6. Januar, sonst bleibt alles wie immer.
// - Der Knopf 🍫 oben rechts schaltet die Streusel ab und wieder an, die Wahl wird gemerkt.
// - Wer im Gerät „Bewegung reduzieren“ eingestellt hat, sieht sie erst nach einem Klick.
// - Im Kochmodus und während der Krümel-Jagd machen die Streusel Pause.
(function () {
  var VON = { monat: 12, tag: 1 }, BIS = { monat: 1, tag: 6 };

  function weihnachtszeit(d) {
    var m = d.getMonth() + 1, t = d.getDate();
    return (m === VON.monat && t >= VON.tag) || (m === BIS.monat && t <= BIS.tag);
  }

  var huelle = document.querySelector(".streusel");
  if (!huelle || !weihnachtszeit(new Date())) return;
  var knopf = huelle.querySelector("button");
  huelle.hidden = false;

  var wurzel = document.documentElement;
  var ruhig = window.matchMedia("(prefers-reduced-motion: reduce)");
  var dunkelSystem = window.matchMedia("(prefers-color-scheme: dark)");
  var gemerkt = null;
  try { gemerkt = localStorage.getItem("streusel"); } catch (e) {}

  // Zeichenfläche über der ganzen Seite, Klicks gehen durch sie hindurch.
  var flaeche = document.createElement("canvas");
  flaeche.className = "streusel-flaeche";
  flaeche.setAttribute("aria-hidden", "true");
  flaeche.hidden = true;
  // Die wichtigsten Angaben direkt hier, nicht nur in style.css: Hat der Browser noch eine
  // ältere style.css im Speicher, landen die Streusel sonst unten unter der Seite.
  flaeche.style.cssText = "position:fixed;top:0;left:0;width:100%;height:100%;z-index:5;pointer-events:none";
  document.body.appendChild(flaeche);
  var stift = flaeche.getContext("2d");

  // Farben wie echte Schokostreusel: Zartbitter, Vollmilch und ab und zu weiße Schokolade.
  // Im dunklen Design etwas heller, damit man sie auf dem dunklen Grund noch sieht.
  var FARBEN = { hell: ["#3B2318", "#5A3A28", "#4A2C1D", "#7A4E33", "#EFE3CF"], dunkel: ["#8C5E44", "#A8765A", "#6F4936", "#C49A7A", "#F3E6D0"] };

  var streusel = [], breite = 0, hoehe = 0, punkt = 1, an = false, schleife = 0, zuletzt = 0;

  function zufall(a, b) { return a + Math.random() * (b - a); }

  function neu(s, oben) {
    s.x = zufall(0, breite);
    s.y = oben ? zufall(-40, -10) : zufall(-hoehe, hoehe);
    s.laenge = zufall(7, 12);
    s.dicke = zufall(2.4, 3.4);
    s.winkel = zufall(0, Math.PI);
    s.drehen = zufall(-2.2, 2.2);
    s.tempo = zufall(28, 62);
    s.wiegen = zufall(10, 28);
    s.phase = zufall(0, Math.PI * 2);
    s.farbe = Math.random() < 0.12 ? 4 : Math.floor(zufall(0, 4));
    return s;
  }

  function groesse() {
    punkt = Math.min(window.devicePixelRatio || 1, 2);
    breite = window.innerWidth; hoehe = window.innerHeight;
    flaeche.width = Math.round(breite * punkt); flaeche.height = Math.round(hoehe * punkt);
    // Auf dem Handy weniger Streusel als auf dem großen Bildschirm.
    var anzahl = Math.max(18, Math.min(70, Math.round(breite * hoehe / 16000)));
    while (streusel.length < anzahl) streusel.push(neu({}, false));
    streusel.length = anzahl;
  }

  function dunkel() {
    var d = wurzel.dataset.theme;
    return d === "dark" || (d !== "light" && dunkelSystem.matches);
  }

  function pause() {
    return wurzel.classList.contains("kochmodus-an") || !!document.querySelector(".spiel.laeuft");
  }

  function male(zeit) {
    schleife = requestAnimationFrame(male);
    var dt = Math.min(0.05, (zeit - (zuletzt || zeit)) / 1000);
    zuletzt = zeit;
    var ruht = pause();
    flaeche.classList.toggle("ruht", ruht);
    flaeche.dataset.zustand = ruht ? "pause" : "laeuft";
    if (ruht) return;
    var farben = FARBEN[dunkel() ? "dunkel" : "hell"];
    stift.setTransform(punkt, 0, 0, punkt, 0, 0);
    stift.clearRect(0, 0, breite, hoehe);
    for (var i = 0; i < streusel.length; i++) {
      var s = streusel[i];
      s.y += s.tempo * dt;
      s.phase += dt * 1.3;
      s.winkel += s.drehen * dt;
      if (s.y > hoehe + 20) neu(s, true);
      var x = s.x + Math.sin(s.phase) * s.wiegen;
      if (x < -20 || x > breite + 20) neu(s, true);
      stift.save();
      stift.translate(x, s.y);
      stift.rotate(s.winkel);
      stift.fillStyle = farben[s.farbe];
      stift.beginPath();
      var l = s.laenge, d = s.dicke;
      if (stift.roundRect) stift.roundRect(-l / 2, -d / 2, l, d, d / 2); else stift.rect(-l / 2, -d / 2, l, d);
      stift.fill();
      stift.restore();
    }
  }

  function setze(wert, merken) {
    an = wert;
    knopf.setAttribute("aria-pressed", an);
    flaeche.hidden = !an;
    cancelAnimationFrame(schleife);
    zuletzt = 0;
    if (an) {
      groesse();
      schleife = requestAnimationFrame(male);
    } else {
      stift.clearRect(0, 0, flaeche.width, flaeche.height);
      flaeche.dataset.zustand = "aus";
    }
    if (merken) {
      gemerkt = an ? "an" : "aus";
      try { localStorage.setItem("streusel", gemerkt); } catch (e) {}
    }
  }

  knopf.addEventListener("click", function () {
    setze(!an, true);
    if (window.goatcounter && window.goatcounter.count) {
      window.goatcounter.count({ path: an ? "streusel-an" : "streusel-aus", title: "Schokostreusel " + (an ? "an" : "aus"), event: true, no_session: true });
    }
  });
  window.addEventListener("resize", function () { if (an) groesse(); });
  // Ändert jemand „Bewegung reduzieren“ und hat selbst noch nichts gewählt, folgen wir dem Gerät.
  if (ruhig.addEventListener) ruhig.addEventListener("change", function () { if (!gemerkt) setze(!ruhig.matches, false); });

  setze(gemerkt ? gemerkt === "an" : !ruhig.matches, false);
})();
