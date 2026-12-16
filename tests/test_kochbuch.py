"""Tests für das Kochbuch-Design: Sprungmarke, zweispaltiges Rezept, Drucken, Kochmodus, Rezeptdaten."""
import json

import pytest
from playwright.sync_api import expect


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


def oeffnen(page, server, netz, wake_lock=True):
    if wake_lock:
        # Wake-Lock-Schnittstelle simulieren, damit der Test auf jedem Browser gleich läuft.
        page.add_init_script("""
            window.__sperren = 0; window.__frei = 0;
            Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: { request: function () {
              window.__sperren++;
              var s = new EventTarget(); s.release = function () { window.__frei++; return Promise.resolve(); };
              return Promise.resolve(s);
            } } });""")
    else:
        page.add_init_script("try { delete Navigator.prototype.wakeLock; } catch (e) {}")
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(server + "/index.html")
    return fehler


def de(page):
    return page.locator('.sprache[data-sprache="de"]')


def test_sprungmarke_steht_oben_und_springt_zum_rezept(page, server, netz, rezept):
    page.set_viewport_size({"width": 390, "height": 800})
    oeffnen(page, server, netz)
    sprung = de(page).locator(".sprungmarke")
    expect(sprung).to_have_text(rezept["de"]["knopf_rezept"] + " ↓")
    expect(sprung).to_be_in_viewport()
    # Die Sprungmarke steht vor dem Einstieg (Foto, Bäcker, Eckdaten).
    assert page.evaluate("""() => { const b = document.querySelector('.sprache[data-sprache=de]');
        return b.querySelector('.sprungmarke').compareDocumentPosition(b.querySelector('.einstieg')) & Node.DOCUMENT_POSITION_FOLLOWING; }""")
    sprung.click()
    expect(de(page).locator(".zutaten h2")).to_be_in_viewport()
    assert page.evaluate("location.hash") == "#rezept-de"


def test_sprungmarke_englisch(page, server, netz, rezept):
    oeffnen(page, server, netz)
    page.click('[data-wahl="en"]')
    en = page.locator('.sprache[data-sprache="en"] .sprungmarke')
    expect(en).to_have_attribute("href", "#rezept-en")
    expect(en).to_contain_text(rezept["en"]["knopf_rezept"])


def test_zwei_spalten_und_zutaten_bleiben_stehen(page, server, netz):
    page.set_viewport_size({"width": 1280, "height": 800})
    oeffnen(page, server, netz)
    zutaten, schritte = de(page).locator(".zutaten"), de(page).locator(".zubereitung")
    z, s = zutaten.bounding_box(), schritte.bounding_box()
    assert z["x"] + z["width"] <= s["x"], "Zutaten sollen links neben den Schritten stehen"
    assert zutaten.evaluate("e => getComputedStyle(e).position") == "sticky"
    # Beim Scrollen durch lange Schritte bleibt die Zutatenliste sichtbar.
    schritte.evaluate("e => e.style.minHeight = '2500px'")
    page.evaluate("window.scrollTo(0, document.querySelector('.sprache:not([hidden]) .zubereitung').getBoundingClientRect().top + scrollY + 1500)")
    expect(zutaten.locator("h2")).to_be_in_viewport()


def test_handy_eine_spalte(page, server, netz):
    page.set_viewport_size({"width": 375, "height": 740})
    oeffnen(page, server, netz)
    z, s = de(page).locator(".zutaten").bounding_box(), de(page).locator(".zubereitung").bounding_box()
    assert z["y"] + z["height"] <= s["y"] + 1, "Auf dem Handy stehen die Zutaten über den Schritten"


def test_drucken_knopf(page, server, netz):
    page.add_init_script("window.__druck = 0; window.print = function () { window.__druck++; };")
    oeffnen(page, server, netz)
    de(page).locator(".drucken").click()
    assert page.evaluate("window.__druck") == 1
    assert page.evaluate("window.__gc")[-1]["path"] == "rezept-drucken"


def test_druckansicht_zeigt_nur_das_rezept(page, server, netz):
    oeffnen(page, server, netz)
    page.emulate_media(media="print")
    expect(de(page).locator(".zutaten")).to_be_visible()
    expect(de(page).locator(".schritte")).to_be_visible()
    for teil in (".leiste", ".kopf-knoepfe", ".helfer", ".galerie", ".bewertung", "footer"):
        expect(de(page).locator(teil).first if teil != ".leiste" else page.locator(teil)).to_be_hidden()


def test_kochmodus_haelt_bildschirm_an(page, server, netz, rezept):
    fehler = oeffnen(page, server, netz)
    knopf = de(page).locator(".kochmodus")
    expect(knopf).to_have_attribute("aria-pressed", "false")
    knopf.click()
    expect(knopf).to_have_attribute("aria-pressed", "true")
    expect(de(page).locator(".kochmodus-info")).to_have_text(rezept["de"]["kochmodus_an"])
    assert page.evaluate("window.__sperren") == 1
    assert page.evaluate("document.documentElement.classList.contains('kochmodus-an')")
    knopf.click()
    expect(knopf).to_have_attribute("aria-pressed", "false")
    expect(de(page).locator(".kochmodus-info")).to_have_text("")
    assert page.evaluate("window.__frei") == 1
    assert fehler == []


def test_kochmodus_ohne_wake_lock(page, server, netz, rezept):
    oeffnen(page, server, netz, wake_lock=False)
    de(page).locator(".kochmodus").click()
    expect(de(page).locator(".kochmodus-info")).to_have_text(rezept["de"]["kochmodus_fehlt"])


def test_rezeptdaten_fuer_suchmaschinen(page, server, netz, rezept):
    oeffnen(page, server, netz)
    daten = json.loads(page.locator('script[type="application/ld+json"]').text_content())
    assert daten["@type"] == "Recipe"
    assert daten["name"] == rezept["de"]["titel"]
    assert daten["recipeIngredient"] == [z for g in rezept["de"]["zutaten"] for z in g["liste"]]
    assert [s["text"] for s in daten["recipeInstructions"]] == rezept["de"]["schritte"]
    assert daten["totalTime"] == "PT1H35M"


def test_schriften_sind_selbst_gehostet(page, server, netz):
    oeffnen(page, server, netz)
    page.evaluate("document.fonts.ready")
    geladen = page.evaluate("[...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/\"/g, ''))")
    assert "Playfair Display" in geladen and "Inter" in geladen
    assert not [a for a in netz.anfragen if "fonts.g" in a["url"]]
