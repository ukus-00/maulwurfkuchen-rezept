"""Browser-Tests für die Nachbacker-Karte.

Supabase wird abgefangen (siehe conftest.py), echte Einträge entstehen nicht.
"""
import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

SUPA = "supabase.co/rest/v1/"
ORDNER = Path(__file__).resolve().parent.parent
EINTRAEGE = [
    {"stadt": "Berlin", "anzahl": 3},
    {"stadt": "München", "anzahl": 1},
    {"stadt": "London (GB)", "anzahl": 2},
    {"stadt": "<img src=x onerror=alert(1)>", "anzahl": 5},  # unbekannter Ort: wird nicht angezeigt
]


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


def oeffnen(page, server, netz, eintraege=EINTRAEGE):
    netz.antwort(SUPA + "rpc/nachbacker_karte", body=eintraege)
    netz.antwort(SUPA + "rpc/bewertung_statistik", body=[{"anzahl": 0, "durchschnitt": None}])
    netz.antwort(SUPA + "rpc/highscore_liste", body=[])
    netz.antwort(SUPA + "nachbacker", status=201)
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(server + "/index.html")
    return fehler


def de(page):
    return page.locator('.sprache[data-sprache="de"] .nachbacker')


def test_karte_zeigt_bekannte_orte(page, server, netz):
    fehler = oeffnen(page, server, netz)
    k = de(page)
    expect(k).to_be_visible()
    expect(k.locator(".punkt")).to_have_count(2)  # Berlin und München, London liegt außerhalb
    expect(k.locator(".nachbacker-zahl")).to_have_text("6× nachgebacken an 3 Orten")
    expect(k.locator(".nachbacker-top li")).to_have_count(3)
    expect(k.locator(".nachbacker-top li").first).to_contain_text("Berlin")
    expect(k.locator(".nachbacker-weitere")).to_contain_text("London (GB) (2×)")
    assert k.locator('.landkarte[data-karte="dach"] img').get_attribute("src").startswith("karte-dach.svg?v=")
    expect(k.locator('.landkarte[data-karte="iberien"]')).to_be_hidden()  # dort hat noch niemand gebacken
    assert "onerror" not in k.inner_html()
    assert fehler == []


def test_punkt_liegt_an_der_richtigen_stelle(page, server, netz):
    oeffnen(page, server, netz)
    punkte = de(page).locator(".punkt")
    expect(punkte).to_have_count(2)
    berlin = de(page).locator('.punkt[title^="Berlin"]').bounding_box()
    muenchen = de(page).locator('.punkt[title^="München"]').bounding_box()
    karte = de(page).locator('.landkarte[data-karte="dach"] img').bounding_box()
    # Berlin liegt nordöstlich von München, beide innerhalb der Karte
    assert berlin["y"] < muenchen["y"] and berlin["x"] > muenchen["x"]
    for p in (berlin, muenchen):
        assert karte["x"] < p["x"] < karte["x"] + karte["width"]
        assert karte["y"] < p["y"] < karte["y"] + karte["height"]
    # Wo öfter gebacken wurde, ist der Punkt größer
    assert berlin["width"] > muenchen["width"]


def test_spanien_bekommt_eigene_karte(page, server, netz):
    oeffnen(page, server, netz, eintraege=EINTRAEGE + [{"stadt": "Madrid (ES)", "anzahl": 1}, {"stadt": "Lisbon (PT)", "anzahl": 2}])
    k = de(page)
    spanien = k.locator('.landkarte[data-karte="iberien"]')
    expect(spanien).to_be_visible()
    expect(spanien.locator("figcaption")).to_have_text("Spanien und Portugal")
    expect(spanien.locator(".punkt")).to_have_count(2)
    expect(k.locator('.landkarte[data-karte="dach"] .punkt')).to_have_count(2)
    expect(k.locator(".nachbacker-weitere")).not_to_contain_text("Madrid")
    # Lissabon liegt westlich von Madrid, beide auf der Spanien-Karte
    madrid = spanien.locator('.punkt[title^="Madrid"]').bounding_box()
    lissabon = spanien.locator('.punkt[title^="Lisbon"]').bounding_box()
    bild = spanien.locator("img").bounding_box()
    assert lissabon["x"] < madrid["x"]
    for p in (madrid, lissabon):
        assert bild["x"] < p["x"] < bild["x"] + bild["width"] and bild["y"] < p["y"] < bild["y"] + bild["height"]


def test_spanischen_ort_eintragen(page, server, netz):
    oeffnen(page, server, netz)
    expect(de(page).locator(".punkt")).to_have_count(2)
    netz.antwort(SUPA + "rpc/nachbacker_karte", body=EINTRAEGE + [{"stadt": "Valencia (ES)", "anzahl": 1}])
    de(page).locator("input[name=stadt]").fill("valencia")
    de(page).locator(".nachbacker-form button").click()
    gesendet = [a for a in netz.an(SUPA + "nachbacker") if a["methode"] == "POST" and "rpc/" not in a["url"]]
    expect(de(page).locator('.landkarte[data-karte="iberien"] .punkt.ich')).to_have_count(1)
    assert json.loads(gesendet[0]["daten"]) == {"stadt": "Valencia (ES)", "sprache": "de"}


def test_leere_karte(page, server, netz, rezept):
    oeffnen(page, server, netz, eintraege=[])
    expect(de(page).locator(".nachbacker-zahl")).to_have_text(rezept["de"]["karte"]["leer"])
    expect(de(page).locator(".punkt")).to_have_count(0)
    expect(de(page).locator(".nachbacker-top")).to_be_hidden()


def test_ohne_datenbank_keine_karte(page, server, netz):
    page.add_init_script("Object.defineProperty(window, 'SUPABASE_URL', { get: () => 'HIER_EINTRAGEN', set: () => {} });")
    page.goto(server + "/index.html")
    expect(de(page)).to_be_hidden()
    assert netz.an("nachbacker") == []


def test_vorschlaege_beim_tippen(page, server, netz):
    oeffnen(page, server, netz)
    feld = de(page).locator("input[name=stadt]")
    expect(de(page).locator(".punkt")).to_have_count(2)
    feld.fill("munch")
    werte = de(page).locator("datalist option").evaluate_all("o => o.map(x => x.value)")
    assert werte[0] == "München"
    feld.fill("Munich")  # englischer Name
    werte = de(page).locator("datalist option").evaluate_all("o => o.map(x => x.value)")
    assert werte[0] == "München"
    assert len(werte) <= 8


def test_eintragen(page, server, netz, rezept):
    oeffnen(page, server, netz)
    expect(de(page).locator(".punkt")).to_have_count(2)
    netz.antwort(SUPA + "rpc/nachbacker_karte", body=[{"stadt": "Köln", "anzahl": 1}] + EINTRAEGE)
    de(page).locator("input[name=stadt]").fill("  köln ")
    de(page).locator(".nachbacker-form button").click()
    expect(de(page).locator(".nachbacker-danke")).to_have_text(rezept["de"]["karte"]["danke"].replace("{stadt}", "Köln"))
    expect(de(page).locator(".nachbacker-form")).to_be_hidden()
    gesendet = [a for a in netz.an(SUPA + "nachbacker") if a["methode"] == "POST" and "rpc/" not in a["url"]]
    assert len(gesendet) == 1
    assert json.loads(gesendet[0]["daten"]) == {"stadt": "Köln", "sprache": "de"}
    expect(de(page).locator(".punkt.ich")).to_have_count(1)
    expect(de(page).locator(".punkt.ich")).to_have_attribute("title", "Köln: 1× nachgebacken")
    assert page.evaluate("localStorage.getItem('nachgebacken')") == "Köln"
    # Beim nächsten Besuch: kein zweites Formular, sondern ein Danke
    page.reload()
    expect(de(page).locator(".nachbacker-danke")).to_contain_text("Du hast schon eingetragen: Köln")
    expect(de(page).locator(".nachbacker-form")).to_be_hidden()


def test_unbekannter_ort_wird_nicht_gesendet(page, server, netz, rezept):
    oeffnen(page, server, netz)
    expect(de(page).locator(".punkt")).to_have_count(2)
    de(page).locator("input[name=stadt]").fill("Bei Oma im Garten")
    de(page).locator(".nachbacker-form button").click()
    expect(de(page).locator(".nachbacker-form .gb-status")).to_have_text(rezept["de"]["karte"]["unbekannt"])
    assert [a for a in netz.an(SUPA + "nachbacker") if "rpc/" not in a["url"]] == []


def test_eintragen_fehlgeschlagen(page, server, netz, rezept):
    oeffnen(page, server, netz)
    expect(de(page).locator(".punkt")).to_have_count(2)
    netz.antwort(SUPA + "nachbacker", status=500, body={"message": "kaputt"})
    de(page).locator("input[name=stadt]").fill("Berlin")
    de(page).locator(".nachbacker-form button").click()
    expect(de(page).locator(".nachbacker-form .gb-status")).to_have_text(rezept["de"]["karte"]["fehler"])
    expect(de(page).locator(".nachbacker-form button")).to_be_enabled()
    assert page.evaluate("localStorage.getItem('nachgebacken')") is None


def test_englisch(page, server, netz, rezept):
    oeffnen(page, server, netz)
    page.click('[data-wahl="en"]')
    en = page.locator('.sprache[data-sprache="en"] .nachbacker')
    expect(en.locator("h2")).to_have_text(rezept["en"]["karte"]["titel"])
    expect(en.locator(".nachbacker-zahl")).to_have_text("Baked 6× in 3 places")
    en.locator("input[name=stadt]").fill("Vienna")
    en.locator(".nachbacker-form button").click()
    expect(en.locator(".nachbacker-danke")).to_contain_text("Wien is on the map now")
    gesendet = [a for a in netz.an(SUPA + "nachbacker") if a["methode"] == "POST" and "rpc/" not in a["url"]]
    assert json.loads(gesendet[0]["daten"]) == {"stadt": "Wien", "sprache": "en"}


def test_spanisch(page, server, netz, rezept):
    oeffnen(page, server, netz)
    page.click('[data-wahl="es"]')
    es = page.locator('.sprache[data-sprache="es"] .nachbacker')
    expect(es.locator("h2")).to_have_text(rezept["es"]["karte"]["titel"])
    expect(es.locator(".nachbacker-zahl")).to_have_text("Horneada 6× en 3 lugares")
    es.locator("input[name=stadt]").fill("Viena")
    es.locator(".nachbacker-form button").click()
    expect(es.locator(".nachbacker-danke")).to_contain_text("ya está en el mapa")
    gesendet = [a for a in netz.an(SUPA + "nachbacker") if a["methode"] == "POST" and "rpc/" not in a["url"]]
    assert json.loads(gesendet[0]["daten"])["sprache"] == "es"


def test_karte_ist_nicht_im_druck(page, server, netz):
    oeffnen(page, server, netz)
    page.emulate_media(media="print")
    expect(de(page)).to_be_hidden()


def test_handy_karte_passt_auf_den_bildschirm(page, server, netz):
    page.set_viewport_size({"width": 320, "height": 640})
    oeffnen(page, server, netz)
    expect(de(page).locator(".punkt")).to_have_count(2)
    assert de(page).locator(".landkarte").first.bounding_box()["width"] <= 320
    assert page.evaluate("document.documentElement.scrollWidth") <= 320


def test_ortsliste_und_karte_passen_zusammen():
    """Alle Orte liegen innerhalb der Karte, Namen sind eindeutig, große Städte sind dabei."""
    s = json.loads((ORDNER / "staedte.json").read_text(encoding="utf-8"))
    dach = [o[0] for o in s["karten"]["dach"]]
    iberien = [o[0] for o in s["karten"]["iberien"]]
    namen = dach + iberien
    assert len(namen) == len(set(namen)) and len(dach) > 2000 and len(iberien) > 1000
    assert all(0 <= o[1] <= 100 and 0 <= o[2] <= 100 for k in s["karten"].values() for o in k)
    for stadt in ("Berlin", "Hamburg", "München", "Köln", "Wien", "Zürich", "Genf", "Frankfurt (Oder)"):
        assert stadt in dach, stadt
    # Spanien und Portugal heißen wie früher in der Weltliste, damit alte Einträge auf die neue Karte rutschen
    for stadt in ("Madrid (ES)", "Barcelona (ES)", "Málaga (ES)", "Lisbon (PT)", "Porto (PT)"):
        assert stadt in iberien, stadt
    assert "London (GB)" in s["welt"] and "Santa Cruz de Tenerife (ES)" in s["welt"]
    assert not set(s["welt"]) & set(namen)
    assert all(ziel in namen for ziel in s["andere"].values())
    for datei in ("karte-dach.svg", "karte-iberien.svg"):
        svg = (ORDNER / datei).read_text(encoding="utf-8")
        assert "http" not in svg.replace('xmlns="http://www.w3.org/2000/svg"', ""), f"{datei} darf nichts von außen nachladen"


def test_datenschutz_erwaehnt_karte():
    rl = json.loads((ORDNER / "rechtliches.json").read_text(encoding="utf-8"))
    for sp, wort in (("de", "Nachbacker-Karte"), ("en", "Bake-along map")):
        titel = [a["titel"] for a in rl[sp]["datenschutz"]["abschnitte"]]
        assert any(wort in x for x in titel)
        assert [x.split(".")[0] for x in titel] == [str(i) for i in range(1, len(titel) + 1)]


def test_sql_fuer_karte_ist_sicher():
    sql = (ORDNER / "werkzeuge" / "supabase-nachbacker.sql").read_text(encoding="utf-8")
    ohne_kommentare = re.sub(r"--[^\n]*", "", sql)
    assert "alter table public.nachbacker enable row level security" in ohne_kommentare
    assert "grant insert on public.nachbacker to anon" in ohne_kommentare
    # Gäste dürfen die Tabelle selbst nicht lesen (also auch keine Zeitpunkte), nur die Zusammenfassung
    assert "grant select" not in ohne_kommentare.replace("grant select, delete on public.nachbacker to authenticated", "")
    assert not re.search(r"for (select|update|delete)\s+to anon", ohne_kommentare)
    # Das Eingabefeld erlaubt nicht mehr Zeichen als die Datenbank
    grenze = int(re.search(r"between 2 and (\d+)", ohne_kommentare).group(1))
    html = (ORDNER / "index.html").read_text(encoding="utf-8")
    assert all(int(x) <= grenze for x in re.findall(r'name="stadt" required maxlength="(\d+)"', html))


def test_aeltere_ortsliste_aus_dem_browser_speicher(page, server, netz):
    """Hat der Browser noch die alte staedte.json (nur eine Karte), funktioniert die Seite trotzdem."""
    alt = {"karte": [["Berlin", 64.5, 30.1], ["München", 47.0, 77.9]], "welt": ["London (GB)"], "andere": {}}
    page.route("**/staedte.json*", lambda r: r.fulfill(status=200, content_type="application/json", body=json.dumps(alt)))
    fehler = oeffnen(page, server, netz)
    expect(de(page).locator('.landkarte[data-karte="dach"] .punkt')).to_have_count(2)
    assert fehler == []
