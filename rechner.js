// Portionsrechner und Einkaufsliste.
// - Backform wählen und/oder Menge (1×, 2×, 4×): alle Mengen in den Zutaten werden umgerechnet
//   (Backform nach Fläche, Menge als Vielfaches).
// - Zutaten abhaken: was abgehakt ist, hast du schon; geteilt wird nur der Rest.
// - Einkaufsliste per WhatsApp teilen.
// Backform, Menge und Haken werden im Browser gemerkt (localStorage) und gelten für DE und EN.
(function () {
  var selects = document.querySelectorAll(".form-wahl");
  if (!selects.length) return;
  var haken = document.querySelectorAll(".einkauf input[type=checkbox]");
  var mal = 1;

  function merke(name, wert) { try { localStorage.setItem(name, wert); } catch (e) {} }
  function lies(name) { try { return localStorage.getItem(name); } catch (e) { return null; } }

  // Zahl schön darstellen: 1.5 -> "1½", 0.5 -> "½"
  function zeigeZahl(x) {
    var ganz = Math.floor(x), halb = x - ganz >= 0.5;
    return (ganz ? String(ganz) : "") + (halb ? "½" : "") || "0";
  }
  function runde(x, art) {
    if (art === "g") {
      var schritt = x < 100 ? 5 : 10;
      return Math.max(5, Math.round(x / schritt) * schritt);
    }
    var s = Number(art) || 0.5;
    return Math.max(s, Math.round(x / s) * s);
  }

  document.querySelectorAll(".menge").forEach(function (m) { m.dataset.original = m.textContent; });
  document.querySelectorAll(".wort").forEach(function (w) { w.dataset.original = w.textContent; });

  function rechne(faktor) {
    var original = Math.abs(faktor - 1) < 0.001;
    document.querySelectorAll(".menge").forEach(function (m) {
      var wort = m.nextSibling && m.nextSibling.nextSibling;
      if (wort && !(wort.classList && wort.classList.contains("wort"))) wort = null;
      if (original) {
        m.textContent = m.dataset.original;
        if (wort) wort.textContent = wort.dataset.original;
        return;
      }
      var art = m.dataset.art;
      var von = runde(Number(m.dataset.von) * faktor, art);
      var bis = m.dataset.bis ? runde(Number(m.dataset.bis) * faktor, art) : von;
      m.textContent = bis > von ? zeigeZahl(von) + "–" + zeigeZahl(bis) : zeigeZahl(von);
      if (wort) wort.textContent = bis > 1 ? wort.dataset.mehr : wort.dataset.eins;
    });
    document.querySelectorAll(".stuecke").forEach(function (p) {
      var n = Math.max(2, Math.round(Number(p.dataset.basis) * faktor));
      p.textContent = p.dataset.text.replace("{n}", n);
    });
    document.querySelectorAll(".rechner-hinweis").forEach(function (p) { p.hidden = original; });
  }

  function waehleForm(id) {
    var faktor = 1;
    selects.forEach(function (s) {
      if (s.querySelector('option[value="' + id + '"]')) s.value = id;
      faktor = Number(s.selectedOptions[0].dataset.faktor) || 1;
    });
    document.querySelectorAll("[data-mal]").forEach(function (b) {
      b.setAttribute("aria-pressed", Number(b.dataset.mal) === mal);
    });
    rechne(faktor * mal);
    aktualisiereLinks();
  }

  // Text der Einkaufsliste für eine Sprache bauen.
  function listenText(block) {
    var knopf = block.querySelector(".whatsapp");
    var s = block.querySelector(".form-wahl");
    var form = s.selectedOptions[0].textContent.replace(/\s*\(.*\)\s*$/, "") + (mal > 1 ? ", " + mal + "×" : "");
    var zeilen = [knopf.dataset.titel.replace("{form}", form)];
    var alleDa = block.querySelectorAll(".einkauf input:not(:checked)").length === 0;
    block.querySelectorAll(".einkauf").forEach(function (ul) {
      var punkte = [];
      ul.querySelectorAll("li").forEach(function (li) {
        if (!alleDa && li.querySelector("input").checked) return;
        punkte.push("• " + li.textContent.replace(/\s+/g, " ").trim());
      });
      if (punkte.length) {
        var h3 = ul.previousElementSibling;
        zeilen.push("", (h3 && h3.tagName === "H3" ? h3.textContent : ""));
        zeilen = zeilen.concat(punkte);
      }
    });
    zeilen.push("", knopf.dataset.rezept + " " + knopf.dataset.link);
    return zeilen.join("\n").replace(/\n\n\n+/g, "\n\n");
  }
  function aktualisiereLinks() {
    document.querySelectorAll(".sprache").forEach(function (block) {
      var knopf = block.querySelector(".whatsapp");
      if (knopf) knopf.href = "https://wa.me/?text=" + encodeURIComponent(listenText(block));
    });
  }

  function gemerkteHaken() {
    try { return JSON.parse(lies("einkauf") || "[]"); } catch (e) { return []; }
  }
  function setzeHaken(liste) {
    haken.forEach(function (h) {
      h.checked = liste.indexOf(h.dataset.id) !== -1;
      h.closest("li").classList.toggle("erledigt", h.checked);
    });
    merke("einkauf", JSON.stringify(liste));
    aktualisiereLinks();
  }

  selects.forEach(function (s) {
    s.addEventListener("change", function () { merke("form", s.value); waehleForm(s.value); });
  });
  document.querySelectorAll("[data-mal]").forEach(function (b) {
    b.addEventListener("click", function () {
      mal = Number(b.dataset.mal) || 1;
      merke("mal", mal);
      waehleForm(selects[0].value);
    });
  });
  haken.forEach(function (h) {
    h.addEventListener("change", function () {
      var liste = gemerkteHaken().filter(function (id) { return id !== h.dataset.id; });
      if (h.checked) liste.push(h.dataset.id);
      setzeHaken(liste);
    });
  });
  document.querySelectorAll(".haken-weg").forEach(function (b) {
    b.addEventListener("click", function () { setzeHaken([]); });
  });

  mal = Number(lies("mal")) || 1;
  if (!document.querySelector('[data-mal="' + mal + '"]')) mal = 1;
  var start = lies("form");
  waehleForm(start && selects[0].querySelector('option[value="' + start + '"]') ? start : selects[0].value);
  setzeHaken(gemerkteHaken());
})();
