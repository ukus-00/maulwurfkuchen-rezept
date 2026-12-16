"""Browser-Tests für die Rezeptseite (index.html).

Supabase, GoatCounter und Web3Forms werden abgefangen (siehe conftest.py).
"""
import json

import pytest
from playwright.sync_api import expect

SUPA = "supabase.co/rest/v1/"


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE", "accept_downloads": True}


def oeffnen(page, server, netz, anzahl=3, schnitt=4.3):
    netz.antwort(SUPA + "rpc/bewertung_statistik", body=[{"anzahl": anzahl, "durchschnitt": schnitt}])
    netz.antwort(SUPA + "bewertungen", status=201)
    netz.antwort("api.web3forms.com", body={"success": True})
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(server + "/index.html")
    return fehler


def de(page):
    return page.locator('.sprache[data-sprache="de"]')


def test_seite_laedt_ohne_fehler(page, server, netz, rezept):
    fehler = oeffnen(page, server, netz)
    expect(page).to_have_title(f'{rezept["de"]["titel"]} · {rezept["en"]["titel"]} · {rezept["es"]["titel"]}')
    expect(de(page).locator("h1")).to_have_text(rezept["de"]["titel"])
    assert fehler == []


def test_zutaten_und_schritte_werden_angezeigt(page, server, netz, rezept):
    oeffnen(page, server, netz)
    zutaten = [z for g in rezept["de"]["zutaten"] for z in g["liste"]]
    expect(de(page).locator(".zutaten li")).to_have_text(zutaten)
    expect(de(page).locator("ol.schritte li")).to_have_text(rezept["de"]["schritte"])


def test_alle_bilder_laden(page, server, netz):
    oeffnen(page, server, netz)
    page.evaluate("document.querySelectorAll('img').forEach(i => i.loading = 'eager')")
    page.wait_for_load_state("load")
    kaputt = page.evaluate("""() => Promise.all([...document.querySelectorAll('.sprache:not([hidden]) img')].map(i =>
        i.decode().then(() => null, () => i.getAttribute('src'))))""")
    assert [k for k in kaputt if k] == []


def test_sprache_wechseln_und_merken(page, server, netz, rezept):
    oeffnen(page, server, netz)
    expect(de(page)).to_be_visible()
    expect(page.locator('.sprache[data-sprache="en"]')).to_be_hidden()
    page.click('[data-wahl="en"]')
    expect(page.locator('.sprache[data-sprache="en"] h1')).to_have_text(rezept["en"]["titel"])
    expect(de(page)).to_be_hidden()
    assert page.evaluate("document.documentElement.lang") == "en"
    page.reload()
    expect(page.locator('.sprache[data-sprache="en"]')).to_be_visible()
    expect(page.locator('[data-wahl="en"]')).to_have_attribute("aria-pressed", "true")


def test_auf_spanisch_wechseln(page, server, netz, rezept):
    oeffnen(page, server, netz)
    expect(page.locator(".leiste [data-wahl]")).to_have_text(["DE", "EN", "ES"])
    page.click('[data-wahl="es"]')
    es = page.locator('.sprache[data-sprache="es"]')
    expect(es.locator("h1")).to_have_text(rezept["es"]["titel"])
    expect(es.locator(".zutaten li")).to_have_text([z for g in rezept["es"]["zutaten"] for z in g["liste"]])
    expect(es.locator("ol.schritte li")).to_have_text(rezept["es"]["schritte"])
    expect(de(page)).to_be_hidden()
    expect(page.locator('.sprache[data-sprache="en"]')).to_be_hidden()
    assert page.evaluate("document.documentElement.lang") == "es"
    page.reload()
    expect(es).to_be_visible()
    expect(page.locator('[data-wahl="es"]')).to_have_attribute("aria-pressed", "true")


@pytest.mark.parametrize("locale,sp", [("es-ES", "es"), ("es-MX", "es"), ("fr-FR", "en")])
def test_browsersprache_bestimmt_den_start(browser, server, locale, sp):
    ctx = browser.new_context(locale=locale)
    page = ctx.new_page()
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(server) else r.fulfill(status=503))
    page.goto(server + "/index.html")
    expect(page.locator(f'.sprache[data-sprache="{sp}"]')).to_be_visible()
    ctx.close()


def test_englischer_browser_startet_auf_englisch(browser, server):
    ctx = browser.new_context(locale="en-US")
    page = ctx.new_page()
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(server) else r.fulfill(status=503))
    page.goto(server + "/index.html")
    expect(page.locator('.sprache[data-sprache="en"]')).to_be_visible()
    ctx.close()


def test_dunkles_design_wird_gemerkt(page, server, netz):
    oeffnen(page, server, netz)
    page.click('[data-design="dark"]')
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.reload()
    assert page.evaluate("document.documentElement.dataset.theme") == "dark"
    page.click('[data-design="system"]')
    assert page.evaluate("document.documentElement.dataset.theme") is None


@pytest.mark.parametrize("sp,datei,name", [("de", "rezept.pdf", "Maulwurfkuchen-Rezept.pdf"),
                                           ("en", "recipe-en.pdf", "Mole-Cake-Recipe.pdf"),
                                           ("es", "receta-es.pdf", "Receta-Tarta-Topo.pdf")])
def test_pdf_download(page, server, netz, sp, datei, name):
    oeffnen(page, server, netz)
    page.click(f'[data-wahl="{sp}"]')
    knopf = page.locator(f'.sprache[data-sprache="{sp}"] header a.knopf')
    expect(knopf).to_have_attribute("href", datei)
    expect(knopf).to_have_attribute("data-goatcounter-click", f"pdf-download-{sp}")
    with page.expect_download() as dl:
        knopf.click()
    assert dl.value.suggested_filename == name
    with open(dl.value.path(), "rb") as f:
        assert f.read(5) == b"%PDF-"


def test_goatcounter_wird_geladen(page, server, netz, rezept):
    oeffnen(page, server, netz)
    skript = page.locator("script[data-goatcounter]")
    expect(skript).to_have_attribute("data-goatcounter", f'https://{rezept["goatcounter_code"]}.goatcounter.com/count')


def test_durchschnitt_wird_angezeigt(page, server, netz):
    oeffnen(page, server, netz, anzahl=3, schnitt=4.3)
    expect(de(page).locator(".schnitt")).to_be_visible()
    expect(de(page).locator(".schnitt")).to_contain_text("4,3")
    expect(de(page).locator(".schnitt")).to_contain_text("3")
    page.click('[data-wahl="en"]')
    expect(page.locator('.sprache[data-sprache="en"] .schnitt')).to_contain_text("4.3")
    page.click('[data-wahl="es"]')
    expect(page.locator('.sprache[data-sprache="es"] .schnitt')).to_contain_text("4,3")


@pytest.mark.parametrize("anzahl,feld", [(0, "schnitt_leer"), (1, "schnitt_eins")])
def test_durchschnitt_sonderfaelle(page, server, netz, rezept, anzahl, feld):
    oeffnen(page, server, netz, anzahl=anzahl, schnitt=5 if anzahl else None)
    erwartet = rezept["de"][feld].replace("{d}", "5,0").replace("{n}", str(anzahl))
    expect(de(page).locator(".schnitt")).to_have_text(erwartet)


def test_bewertung_abschicken(page, server, netz):
    oeffnen(page, server, netz)
    bereich = de(page).locator(".bewertung")
    expect(bereich.locator(".bew-form")).to_be_hidden()
    bereich.locator('.sterne button[data-n="4"]').click()
    expect(bereich.locator(".sterne button.an")).to_have_count(4)
    expect(bereich.locator(".bew-form")).to_be_visible()
    bereich.locator("textarea").fill("  Sehr lecker!  ")
    bereich.locator(".bew-form button").click()
    expect(bereich.locator(".danke")).to_be_visible()
    gesendet = [a for a in netz.an(SUPA + "bewertungen") if a["methode"] == "POST"]
    assert len(gesendet) == 1
    assert json.loads(gesendet[0]["daten"]) == {"sterne": 4, "kommentar": "Sehr lecker!", "sprache": "de"}
    assert page.evaluate("window.__gc")[0]["path"] == "bewertung-4-sterne"
    # Nach dem Neuladen bleibt die Bewertung gesperrt.
    page.reload()
    expect(de(page).locator(".sterne button.an")).to_have_count(4)
    expect(de(page).locator('.sterne button[data-n="5"]')).to_be_disabled()
    expect(de(page).locator(".bewertung .danke")).to_be_visible()


def test_bewertung_ohne_kommentar_sendet_null(page, server, netz):
    oeffnen(page, server, netz)
    page.click('[data-wahl="en"]')
    bereich = page.locator('.sprache[data-sprache="en"] .bewertung')
    bereich.locator('.sterne button[data-n="5"]').click()
    bereich.locator(".bew-form button").click()
    expect(bereich.locator(".danke")).to_be_visible()
    daten = json.loads(netz.an(SUPA + "bewertungen")[0]["daten"])
    assert daten == {"sterne": 5, "kommentar": None, "sprache": "en"}


def test_bewertung_fehler_wird_gemeldet(page, server, netz, rezept):
    oeffnen(page, server, netz)
    netz.antwort(SUPA + "bewertungen", status=500)
    bereich = de(page).locator(".bewertung")
    bereich.locator('.sterne button[data-n="2"]').click()
    bereich.locator(".bew-form button").click()
    expect(bereich.locator(".gb-status")).to_have_text(rezept["de"]["bewertung_fehler"])
    expect(bereich.locator(".bew-form button")).to_be_enabled()
    expect(bereich.locator(".danke")).to_be_hidden()
    assert page.evaluate("localStorage.getItem('bewertung')") is None


def test_nachricht_an_nico(page, server, netz):
    oeffnen(page, server, netz)
    form = de(page).locator(".gb-form")
    expect(form).to_be_visible()
    form.locator('input[name="name"]').fill("Testgast")
    form.locator('textarea[name="message"]').fill("Hallo Nico")
    form.locator('button[type="submit"]').click()
    expect(de(page).locator(".gb-danke")).to_be_visible()
    daten = json.loads(netz.an("api.web3forms.com")[0]["daten"])
    assert daten["name"] == "Testgast" and daten["message"] == "Hallo Nico"
    assert daten["access_key"] and daten["botcheck"] is False
    assert "(DE)" in daten["subject"]


def test_nachricht_fehler_wird_gemeldet(page, server, netz, rezept):
    oeffnen(page, server, netz)
    netz.antwort("api.web3forms.com", body={"success": False, "message": "nein"})
    form = de(page).locator(".gb-form")
    form.locator('input[name="name"]').fill("Testgast")
    form.locator('textarea[name="message"]').fill("Hallo")
    form.locator('button[type="submit"]').click()
    expect(form.locator(".gb-status")).to_have_text(rezept["de"]["gb_fehler"])
    expect(form.locator('button[type="submit"]')).to_be_enabled()


def test_leere_nachricht_wird_nicht_gesendet(page, server, netz):
    oeffnen(page, server, netz)
    de(page).locator('.gb-form button[type="submit"]').click()
    page.wait_for_timeout(300)
    assert netz.an("api.web3forms.com") == []


def test_handy_ansicht_ohne_seitliches_scrollen(browser, server):
    ctx = browser.new_context(viewport={"width": 375, "height": 740}, locale="de-DE", is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(server) else r.fulfill(status=503))
    page.goto(server + "/index.html")
    breite = page.evaluate("document.documentElement.scrollWidth")
    assert breite <= 375, f"Seite ist {breite}px breit"
    ctx.close()


@pytest.mark.parametrize("sp,link,titel", [
    ("de", "Datenschutz", "Datenschutzerklärung"), ("en", "Privacy policy", "Privacy policy"),
])
def test_datenschutz_verlinkt(page, server, netz, sp, link, titel):
    fehler = oeffnen(page, server, netz)
    page.click(f'[data-wahl="{sp}"]')
    page.locator(f'.sprache[data-sprache="{sp}"] footer').get_by_role("link", name=link, exact=True).click()
    block = page.locator(f'.sprache[data-sprache="{sp}"]')
    expect(block.locator("h1")).to_have_text(titel)
    expect(block.locator("section.karte").first).to_be_visible()
    block.get_by_role("link", name="←").click()
    expect(page.locator(f'.sprache[data-sprache="{sp}"] .sterne')).to_be_visible()
    assert fehler == []
