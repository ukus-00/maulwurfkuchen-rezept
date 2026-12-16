"""Tests für den Schneefall-Modus: Schokostreusel zur Weihnachtszeit."""
import datetime

import pytest
from playwright.sync_api import expect

WEIHNACHTEN = datetime.datetime(2026, 12, 16, 12, 0)
SOMMER = datetime.datetime(2026, 7, 16, 12, 0)


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


def oeffnen(page, server, datum=WEIHNACHTEN, pfad="/index.html"):
    page.clock.set_fixed_time(datum)
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(server + pfad)
    return fehler


def knopf(page):
    return page.locator(".streusel button")


def flaeche(page):
    return page.locator(".streusel-flaeche")


@pytest.mark.parametrize("pfad", ["/index.html", "/en.html"])
def test_streusel_rieseln_zur_weihnachtszeit(page, server, netz, pfad):
    fehler = oeffnen(page, server, pfad=pfad)
    expect(knopf(page)).to_be_visible()
    expect(knopf(page)).to_have_attribute("aria-pressed", "true")
    expect(flaeche(page)).to_have_attribute("data-zustand", "laeuft")
    page.wait_for_function("() => { const c = document.querySelector('.streusel-flaeche'); "
                           "return c.getContext('2d').getImageData(0, 0, c.width, c.height).data.some(x => x); }")
    # Die Streusel liegen über der Seite, Klicks gehen aber durch sie hindurch.
    assert flaeche(page).evaluate("c => getComputedStyle(c).pointerEvents") == "none"
    page.click('[data-wahl="en"]' if pfad == "/index.html" else '[data-wahl="de"]')
    assert not fehler


def test_ausserhalb_der_weihnachtszeit_keine_streusel(page, server, netz):
    fehler = oeffnen(page, server, datum=SOMMER)
    expect(knopf(page)).to_be_hidden()
    expect(flaeche(page)).to_have_count(0)
    assert not fehler


@pytest.mark.parametrize("datum,an", [
    (datetime.datetime(2026, 11, 30, 23, 0), False),
    (datetime.datetime(2026, 12, 1, 8, 0), True),
    (datetime.datetime(2027, 1, 6, 20, 0), True),
    (datetime.datetime(2027, 1, 7, 8, 0), False),
])
def test_weihnachtszeit_geht_vom_1_dezember_bis_6_januar(page, server, netz, datum, an):
    oeffnen(page, server, datum=datum)
    expect(knopf(page)).to_be_visible() if an else expect(knopf(page)).to_be_hidden()


def test_ein_klick_schaltet_ab_und_die_wahl_wird_gemerkt(page, server, netz):
    oeffnen(page, server)
    knopf(page).click()
    expect(knopf(page)).to_have_attribute("aria-pressed", "false")
    expect(flaeche(page)).to_be_hidden()
    expect(flaeche(page)).to_have_attribute("data-zustand", "aus")
    assert page.evaluate("localStorage.getItem('streusel')") == "aus"
    assert page.evaluate("window.__gc.map(x => x.path)") == ["streusel-aus"]
    page.reload()
    expect(knopf(page)).to_have_attribute("aria-pressed", "false")
    expect(flaeche(page)).to_be_hidden()
    knopf(page).click()
    expect(flaeche(page)).to_have_attribute("data-zustand", "laeuft")
    page.reload()
    expect(knopf(page)).to_have_attribute("aria-pressed", "true")


def test_bewegung_reduzieren_startet_ohne_streusel(page, server, netz):
    page.emulate_media(reduced_motion="reduce")
    oeffnen(page, server)
    expect(knopf(page)).to_be_visible()
    expect(knopf(page)).to_have_attribute("aria-pressed", "false")
    expect(flaeche(page)).to_be_hidden()
    # Wer sie trotzdem sehen möchte, schaltet sie selbst ein.
    knopf(page).click()
    expect(flaeche(page)).to_have_attribute("data-zustand", "laeuft")


def test_kochmodus_macht_pause(page, server, netz):
    page.add_init_script("Object.defineProperty(navigator, 'wakeLock', { configurable: true, value: { request: function () {"
                         " var s = new EventTarget(); s.release = function () { return Promise.resolve(); }; return Promise.resolve(s); } } });")
    oeffnen(page, server)
    expect(flaeche(page)).to_have_attribute("data-zustand", "laeuft")
    koch = page.locator('.sprache[data-sprache="de"] .kochmodus')
    koch.click()
    expect(flaeche(page)).to_have_attribute("data-zustand", "pause")
    expect(flaeche(page)).to_have_css("opacity", "0")
    koch.click()
    expect(flaeche(page)).to_have_attribute("data-zustand", "laeuft")


def test_kruemel_jagd_macht_pause(page, server, netz):
    oeffnen(page, server)
    start = page.locator('.sprache[data-sprache="de"] .spiel-start')
    start.scroll_into_view_if_needed()
    start.click()
    expect(page.locator('.sprache[data-sprache="de"] .spiel.laeuft')).to_have_count(1)
    expect(flaeche(page)).to_have_attribute("data-zustand", "pause")


def test_drucken_ohne_streusel(page, server, netz):
    oeffnen(page, server)
    page.emulate_media(media="print")
    expect(flaeche(page)).to_be_hidden()
    expect(knopf(page)).to_be_hidden()


def test_handy_320_pixel_ohne_seitliches_scrollen(page, server, netz):
    page.set_viewport_size({"width": 320, "height": 640})
    oeffnen(page, server)
    expect(knopf(page)).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth") <= 320
    box = page.locator(".leiste").bounding_box()
    assert box["x"] >= 0 and box["x"] + box["width"] <= 320


def test_streusel_liegen_ueber_der_ganzen_seite_auch_mit_alter_style_css(page, server, netz):
    """Hat der Browser noch eine style.css ohne Streusel-Regeln, müssen sie trotzdem oben liegen."""
    page.route("**/style.css*", lambda route: route.fulfill(status=200, content_type="text/css", body="body{margin:0}"))
    page.set_viewport_size({"width": 1280, "height": 800})
    oeffnen(page, server)
    expect(flaeche(page)).to_have_attribute("data-zustand", "laeuft")
    for y in (0, 99999):
        page.evaluate(f"window.scrollTo(0, {y})")
        box = flaeche(page).bounding_box()
        assert box == {"x": 0, "y": 0, "width": 1280, "height": 800}
    assert flaeche(page).evaluate("c => getComputedStyle(c).position") == "fixed"
    # Die Seite wird durch die Streusel nicht länger (im selben Moment gemessen, mit und ohne Zeichenfläche).
    mit, ohne = flaeche(page).evaluate("""c => { const a = document.documentElement.scrollHeight; c.style.display = 'none';
        const b = document.documentElement.scrollHeight; c.style.display = ''; return [a, b]; }""")
    assert mit == ohne
