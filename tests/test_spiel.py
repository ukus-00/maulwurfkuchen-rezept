"""Browser-Tests für die Krümel-Jagd (Hau den Maulwurf) und die Bestenliste.

Supabase wird abgefangen (siehe conftest.py), echte Einträge entstehen nicht.
"""
import json
from pathlib import Path

import pytest
from playwright.sync_api import expect

SUPA = "supabase.co/rest/v1/"
LISTE = [{"name": "Anna", "punkte": 42}, {"name": "Jonas", "punkte": 37}]
ORDNER = Path(__file__).resolve().parent.parent


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


def oeffnen(page, server, netz, liste=LISTE, dauer=2):
    netz.antwort(SUPA + "rpc/highscore_liste", body=liste)
    netz.antwort(SUPA + "rpc/bewertung_statistik", body=[{"anzahl": 0, "durchschnitt": None}])
    netz.antwort(SUPA + "highscores", status=201)
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(server + "/index.html")
    # Kürzere Runde, damit die Tests schnell sind.
    page.evaluate(f"document.querySelectorAll('.spiel').forEach(s => s.dataset.dauer = {dauer})")
    return fehler


def de(page):
    return page.locator('.sprache[data-sprache="de"]')


def treffe_einen(page):
    """Wartet, bis ein Maulwurf auftaucht, und haut drauf."""
    loch = de(page).locator(".loch.oben").first
    expect(loch).to_be_visible(timeout=3000)
    loch.dispatch_event("pointerdown")


def test_spiel_und_bestenliste_werden_angezeigt(page, server, netz, rezept):
    fehler = oeffnen(page, server, netz)
    t = rezept["de"]["spiel"]
    expect(de(page).locator(".spiel h2")).to_have_text(t["titel"])
    expect(de(page).locator(".loch")).to_have_count(9)
    expect(de(page).locator(".bestenliste li")).to_have_count(2)
    expect(de(page).locator(".bestenliste li").first).to_contain_text("Anna")
    expect(de(page).locator(".bestenliste li").first).to_contain_text("42 Krümel")
    expect(de(page).locator(".bestenliste-karte")).to_contain_text(t["preis"])
    assert fehler == []


def test_krone_neben_dem_rezept_zeigt_platz_eins(page, server, netz):
    oeffnen(page, server, netz)
    krone = de(page).locator(".rezept-kopf .spiel-krone")
    expect(krone).to_be_visible()
    expect(krone).to_contain_text("Anna führt die Krümel-Jagd mit 42 Krümeln an und bekommt das nächste Stück")
    expect(krone.locator("a")).to_have_attribute("href", "#spiel-de")


def test_leere_bestenliste(page, server, netz, rezept):
    oeffnen(page, server, netz, liste=[])
    expect(de(page).locator(".bestenliste li")).to_have_text([rezept["de"]["spiel"]["leer"]])
    expect(de(page).locator(".spiel-krone")).to_be_hidden()


def test_ohne_datenbank_kein_eintragen(page, server, netz):
    netz.antwort(SUPA + "rpc/highscore_liste", status=404, body={"message": "fehlt"})
    page.goto(server + "/index.html")
    expect(de(page).locator(".spiel-krone")).to_be_hidden()
    expect(de(page).locator(".spiel")).to_be_visible()


def test_treffer_zaehlt_und_runde_endet(page, server, netz):
    fehler = oeffnen(page, server, netz)
    de(page).locator(".spiel-start").click()
    expect(de(page).locator(".spiel-start")).to_be_hidden()
    treffe_einen(page)
    punkte = int(de(page).locator(".spiel-punkte").inner_text())
    assert punkte in (1, 3)  # Maulwurf oder goldene Banane
    expect(de(page).locator(".spiel-ergebnis")).to_contain_text("Zeit um!", timeout=4000)
    expect(de(page).locator(".spiel-start")).to_have_text("Nochmal spielen")
    expect(de(page).locator(".loch.oben")).to_have_count(0)
    expect(de(page).locator(".spiel-rekord")).to_contain_text("Dein Rekord")
    assert page.evaluate("localStorage.getItem('spiel-rekord')") == str(int(de(page).locator(".spiel-punkte").inner_text()))
    assert fehler == []


def test_ohne_spielen_gibt_es_keine_punkte(page, server, netz):
    oeffnen(page, server, netz)
    de(page).locator(".loch").first.dispatch_event("pointerdown")
    expect(de(page).locator(".spiel-punkte")).to_have_text("0")


def test_null_punkte_kein_eintrag(page, server, netz):
    oeffnen(page, server, netz, dauer=1)
    de(page).locator(".spiel-start").click()
    expect(de(page).locator(".spiel-ergebnis")).to_contain_text("0 Krümel", timeout=3000)
    expect(de(page).locator(".spiel-form")).to_be_hidden()


def test_eintragen_in_bestenliste(page, server, netz, rezept):
    oeffnen(page, server, netz)
    de(page).locator(".spiel-start").click()
    treffe_einen(page)
    form = de(page).locator(".spiel-form")
    expect(form).to_be_visible(timeout=4000)
    punkte = int(de(page).locator(".spiel-punkte").inner_text())
    form.locator("input").fill("  <b>Kim</b>  ")
    # Nach dem Eintragen liefert die Datenbank die neue Liste mit Kim auf Platz 1.
    netz.antwort(SUPA + "rpc/highscore_liste", body=[{"name": "<b>Kim</b>", "punkte": 99}] + LISTE)
    form.locator("button").click()
    expect(form).to_be_hidden()
    gesendet = [a for a in netz.an(SUPA + "highscores") if a["methode"] == "POST"]
    assert len(gesendet) == 1
    assert json.loads(gesendet[0]["daten"]) == {"name": "<b>Kim</b>", "punkte": punkte, "sprache": "de"}
    erster = de(page).locator(".bestenliste li").first
    expect(erster).to_contain_text("<b>Kim</b>")  # als Text, nicht als HTML
    expect(erster).to_have_class("erster ich")
    assert de(page).locator(".bestenliste b").count() == 0
    expect(de(page).locator(".spiel-ergebnis")).to_contain_text(rezept["de"]["spiel"]["eingetragen"])
    assert page.evaluate("localStorage.getItem('spiel-name')") == "<b>Kim</b>"


def test_platz_eins_bekommt_das_naechste_stueck(page, server, netz, rezept):
    # Wer mehr Punkte hat als der bisherige Platz 1, erfährt das sofort.
    # In der Liste steht der Name aber erst nach der Freigabe im Admin-Bereich.
    oeffnen(page, server, netz, liste=[])
    de(page).locator(".spiel-start").click()
    treffe_einen(page)
    form = de(page).locator(".spiel-form")
    expect(form).to_be_visible(timeout=4000)
    form.locator("input").fill("Kim")
    form.locator("button").click()
    expect(de(page).locator(".spiel-ergebnis")).to_contain_text(rezept["de"]["spiel"]["vorne"])
    expect(de(page).locator(".spiel-krone")).to_be_hidden()
    expect(de(page).locator(".bestenliste li")).to_have_text([rezept["de"]["spiel"]["leer"]])


def test_nicht_freigegebener_eintrag_steht_nicht_in_der_liste(page, server, netz, rezept):
    oeffnen(page, server, netz)
    de(page).locator(".spiel-start").click()
    treffe_einen(page)
    form = de(page).locator(".spiel-form")
    expect(form).to_be_visible(timeout=4000)
    form.locator("input").fill("Kim")
    form.locator("button").click()
    # Die Datenbank liefert weiter nur die freigegebenen Einträge.
    expect(de(page).locator(".spiel-ergebnis")).to_contain_text(rezept["de"]["spiel"]["eingetragen"])
    expect(de(page).locator(".bestenliste li")).to_have_count(2)
    expect(de(page).locator(".bestenliste")).not_to_contain_text("Kim")
    assert "freigegeben" in rezept["de"]["spiel"]["eingetragen"]


def test_unmoegliche_punkte_werden_nicht_gesendet(page, server, netz):
    oeffnen(page, server, netz)
    de(page).locator(".spiel-start").click()
    treffe_einen(page)
    form = de(page).locator(".spiel-form")
    expect(form).to_be_visible(timeout=4000)
    page.evaluate("document.querySelector('.sprache[data-sprache=\"de\"] .spiel-form').dataset.punkte = 150")
    form.locator("input").fill("Kim")
    form.locator("button").click()
    page.wait_for_timeout(300)
    assert [a for a in netz.an(SUPA + "highscores") if a["methode"] == "POST"] == []


def test_eintragen_fehlgeschlagen(page, server, netz, rezept):
    oeffnen(page, server, netz)
    netz.antwort(SUPA + "highscores", status=500, body={"message": "kaputt"})
    de(page).locator(".spiel-start").click()
    treffe_einen(page)
    form = de(page).locator(".spiel-form")
    expect(form).to_be_visible(timeout=4000)
    form.locator("input").fill("Kim")
    form.locator("button").click()
    expect(form.locator(".gb-status")).to_have_text(rezept["de"]["spiel"]["fehler"])
    expect(form.locator("button")).to_be_enabled()


def test_englisch(page, server, netz, rezept):
    oeffnen(page, server, netz)
    page.click('[data-wahl="en"]')
    en = page.locator('.sprache[data-sprache="en"]')
    expect(en.locator(".spiel h2")).to_have_text(rezept["en"]["spiel"]["titel"])
    expect(en.locator(".spiel-krone")).to_contain_text("Anna leads the Crumb Hunt with 42 crumbs")
    expect(en.locator(".bestenliste li").first).to_contain_text("42 crumbs")


def test_spanisch(page, server, netz, rezept):
    oeffnen(page, server, netz)
    page.click('[data-wahl="es"]')
    es = page.locator('.sprache[data-sprache="es"]')
    expect(es.locator(".spiel h2")).to_have_text(rezept["es"]["spiel"]["titel"])
    expect(es.locator(".spiel-krone")).to_contain_text("Anna lidera la Caza de Migas con 42 migas")
    expect(es.locator(".bestenliste li").first).to_contain_text("42 migas")


def test_spiel_ist_nicht_im_druck(page, server, netz):
    oeffnen(page, server, netz)
    page.emulate_media(media="print")
    expect(de(page).locator(".spiel-bereich")).to_be_hidden()
    expect(de(page).locator(".spiel-krone")).to_be_hidden()


def test_handy_spielfeld_passt_auf_den_bildschirm(page, server, netz):
    page.set_viewport_size({"width": 360, "height": 740})
    oeffnen(page, server, netz)
    breite = de(page).locator(".spiel-feld").bounding_box()["width"]
    assert breite <= 360
    assert page.evaluate("document.documentElement.scrollWidth") <= 360


def test_datenschutz_erwaehnt_bestenliste(rezept):
    rl = json.loads((ORDNER / "rechtliches.json").read_text(encoding="utf-8"))
    for sp, wort in (("de", "Krümel-Jagd"), ("en", "Crumb Hunt")):
        titel = [a["titel"] for a in rl[sp]["datenschutz"]["abschnitte"]]
        assert any(wort in x for x in titel)
        assert [x.split(".")[0] for x in titel] == [str(i) for i in range(1, len(titel) + 1)]


def test_sql_fuer_bestenliste_ist_sicher():
    sql = (ORDNER / "werkzeuge" / "supabase-highscore.sql").read_text(encoding="utf-8")
    assert "enable row level security" in sql
    # Gäste dürfen nur Name, Punkte und Sprache schicken, also sich nicht selbst freigeben.
    assert "revoke all on public.highscores from anon" in sql
    assert "grant insert (name, punkte, sprache) on public.highscores to anon" in sql
    assert "freigegeben = false" in sql
    # Gäste dürfen die Tabelle selbst nicht lesen, nur die Top-5-Funktion
    assert "grant select" not in sql.replace("grant select, delete on public.highscores to authenticated", "")
    assert "limit 5" in sql
    # Öffentlich sind nur freigegebene Einträge.
    assert "where h.freigegeben" in sql
    # Admins dürfen nur die Freigabe ändern, nicht Name oder Punkte.
    assert "grant update (freigegeben) on public.highscores to authenticated" in sql


def test_punkte_grenze_passt_ueberall_zusammen():
    import re
    sql = (ORDNER / "werkzeuge" / "supabase-highscore.sql").read_text(encoding="utf-8")
    grenzen = set(re.findall(r"punkte between 1 and (\d+)", sql))
    assert grenzen == {"100"}
    for datei in ("spiel.js", "admin.html"):
        assert "var MAX_PUNKTE = 100;" in (ORDNER / datei).read_text(encoding="utf-8")
