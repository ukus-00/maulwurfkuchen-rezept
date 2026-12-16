// Helfer beim Kochen: Drucken und Kochmodus (Bildschirm bleibt an).
(function () {
  // ---------- Drucken ----------
  document.querySelectorAll(".drucken").forEach(function (b) {
    b.addEventListener("click", function () {
      if (window.goatcounter && window.goatcounter.count) {
        window.goatcounter.count({ path: "rezept-drucken", title: "Rezept drucken", event: true, no_session: true });
      }
      window.print();
    });
  });

  // ---------- Kochmodus ----------
  // Hält mit der Wake-Lock-Schnittstelle den Bildschirm an und macht die Schrift größer.
  // Der Browser gibt die Sperre frei, wenn man den Tab wechselt; beim Zurückkommen holen wir sie neu.
  var knoepfe = document.querySelectorAll(".kochmodus");
  var infos = document.querySelectorAll(".kochmodus-info");
  var an = false, sperre = null;
  var kann = "wakeLock" in navigator;

  function info(text) {
    infos.forEach(function (p) { p.textContent = text ? p.dataset[text] : ""; });
  }

  function sperren() {
    if (!kann || !an || document.visibilityState !== "visible") return Promise.resolve();
    return navigator.wakeLock.request("screen").then(function (s) {
      sperre = s;
      s.addEventListener("release", function () { if (sperre === s) sperre = null; });
    }).catch(function () { sperre = null; });
  }

  function setze(wert) {
    an = wert;
    document.documentElement.classList.toggle("kochmodus-an", an);
    knoepfe.forEach(function (b) { b.setAttribute("aria-pressed", an); });
    if (an) {
      info(kann ? "an" : "fehlt");
      sperren().then(function () { if (an && kann && !sperre) info("fehlt"); });
      if (window.goatcounter && window.goatcounter.count) {
        window.goatcounter.count({ path: "kochmodus", title: "Kochmodus", event: true, no_session: true });
      }
    } else {
      info("");
      if (sperre) { sperre.release().catch(function () {}); sperre = null; }
    }
  }

  knoepfe.forEach(function (b) {
    b.addEventListener("click", function () { setze(!an); });
  });
  document.addEventListener("visibilitychange", function () {
    if (an && !sperre) sperren();
  });
})();
