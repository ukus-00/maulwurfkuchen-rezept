"""Tests für Portionsrechner, Einkaufsliste (WhatsApp) und die Vorschau beim Teilen."""
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlparse

import pytest
from PIL import Image
from playwright.sync_api import expect

from conftest import ORDNER


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


def oeffnen(page, server, netz, datei="index.html"):
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(f"{server}/{datei}")
    return fehler


def de(page):
    return page.locator('.sprache[data-sprache="de"]')


def en(page):
    return page.locator('.sprache[data-sprache="en"]')


def whatsapp_text(page, block):
    href = block.locator(".whatsapp").get_attribute("href")
    assert href.startswith("https://wa.me/?text=")
    return parse_qs(urlparse(href).query)["text"][0]


# ---------- Portionsrechner ----------

def test_original_mengen_bleiben_unveraendert(page, server, netz, rezept):
    fehler = oeffnen(page, server, netz)
    zutaten = [z for g in rezept["de"]["zutaten"] for z in g["liste"]]
    expect(de(page).locator(".einkauf li")).to_have_text(zutaten)
    expect(de(page).locator(".form-wahl")).to_have_value(rezept["rechner"]["standard"])
    expect(de(page).locator(".stuecke")).to_have_text("reicht für ca. 12 Stücke")
    expect(de(page).locator(".rechner-hinweis")).to_be_hidden()
    assert fehler == []


def test_kleinere_form_rechnet_mengen_um(page, server, netz):
    oeffnen(page, server, netz)
    de(page).locator(".form-wahl").select_option("s20")
    liste = de(page).locator(".einkauf li")
    # Fläche 20 cm / 26 cm = 0,59
    expect(liste.nth(0)).to_have_text("75 g weiche Butter")
    expect(liste.nth(2)).to_have_text("2 Eier")
    expect(liste.nth(4)).to_have_text("1–2 EL Kakaopulver")
    expect(liste.nth(9)).to_have_text("etwas Butter für die Form")
    expect(liste.nth(10)).to_have_text("2 Bananen (ca. 270 g)")
    expect(de(page).locator(".stuecke")).to_have_text("reicht für ca. 7 Stücke")
    expect(de(page).locator(".rechner-hinweis")).to_be_visible()


def test_einzahl_und_halbe_mengen(page, server, netz):
    oeffnen(page, server, netz)
    de(page).locator(".form-wahl").select_option("s18")
    liste = de(page).locator(".einkauf li")
    expect(liste.nth(2)).to_have_text("1 Ei")
    expect(liste.nth(13)).to_have_text("½ Packung Vanillezucker")
    expect(liste.nth(12)).to_have_text("1½ Packungen Sahnesteif")


def test_blech_und_zurueck_zum_original(page, server, netz, rezept):
    oeffnen(page, server, netz)
    wahl = de(page).locator(".form-wahl")
    wahl.select_option("blech")
    expect(de(page).locator(".einkauf li").nth(1)).to_have_text("270 g Zucker")
    wahl.select_option("s26")
    zutaten = [z for g in rezept["de"]["zutaten"] for z in g["liste"]]
    expect(de(page).locator(".einkauf li")).to_have_text(zutaten)


def test_form_gilt_fuer_beide_sprachen_und_wird_gemerkt(page, server, netz):
    oeffnen(page, server, netz)
    de(page).locator(".form-wahl").select_option("s20")
    page.click('[data-wahl="en"]')
    expect(en(page).locator(".form-wahl")).to_have_value("s20")
    expect(en(page).locator(".einkauf li").nth(2)).to_have_text("2 eggs")
    expect(en(page).locator(".einkauf li").nth(7)).to_have_text("1 pinch of salt")
    page.reload()
    expect(en(page).locator(".form-wahl")).to_have_value("s20")
    expect(en(page).locator(".einkauf li").nth(0)).to_have_text("75 g soft butter")


# ---------- Einkaufsliste ----------

def test_whatsapp_liste_enthaelt_alle_zutaten(page, server, netz, rezept):
    oeffnen(page, server, netz)
    text = whatsapp_text(page, de(page))
    assert text.startswith("🛒 Einkaufsliste: Maulwurfkuchen mit Banane (Springform Ø 26 cm)")
    for g in rezept["de"]["zutaten"]:
        assert g["gruppe"] in text
        for z in g["liste"]:
            assert "• " + z in text
    assert text.endswith("Rezept: " + rezept["website_url"])
    assert whatsapp_text(page, en(page)).endswith("Recipe: " + rezept["website_url"] + "en.html")


def test_abgehakte_zutaten_werden_nicht_geteilt(page, server, netz):
    oeffnen(page, server, netz)
    de(page).locator(".form-wahl").select_option("s20")
    de(page).get_by_text("weiche Butter").click()
    expect(de(page).locator(".einkauf li").nth(0)).to_have_class("erledigt")
    text = whatsapp_text(page, de(page))
    assert "(Springform Ø 20 cm)" in text
    assert "weiche Butter" not in text
    assert "• 70 g Zucker" in text
    # Haken gilt auch auf Englisch und bleibt nach dem Neuladen.
    page.reload()
    expect(de(page).locator(".einkauf input").nth(0)).to_be_checked()
    expect(en(page).locator(".einkauf input").nth(0)).to_be_checked()
    de(page).locator(".haken-weg").click()
    expect(de(page).locator(".einkauf input:checked")).to_have_count(0)
    assert "weiche Butter" in whatsapp_text(page, de(page))


def test_ganze_gruppe_abgehakt_laesst_ueberschrift_weg(page, server, netz, rezept):
    oeffnen(page, server, netz)
    teig = de(page).locator(".einkauf").nth(0).locator("input")
    for i in range(teig.count()):
        teig.nth(i).check()
    text = whatsapp_text(page, de(page))
    assert rezept["de"]["zutaten"][0]["gruppe"] not in text
    assert rezept["de"]["zutaten"][1]["gruppe"] in text


# ---------- Vorschau beim Teilen ----------

class Meta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.werte = {}
        self.html_attr = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.html_attr = a
        if tag == "meta" and ("property" in a or "name" in a):
            self.werte[a.get("property") or a.get("name")] = a.get("content")
        if tag == "link" and a.get("rel") == "canonical":
            self.werte["canonical"] = a["href"]


def meta(datei):
    p = Meta()
    p.feed((ORDNER / datei).read_text(encoding="utf-8"))
    return p


@pytest.mark.parametrize("datei,sp,url", [("index.html", "de", ""), ("en.html", "en", "en.html"), ("es.html", "es", "es.html")])
def test_vorschau_tags(datei, sp, url, rezept):
    m = meta(datei)
    w = m.werte
    basis = rezept["website_url"]
    assert m.html_attr["lang"] == sp
    assert w["og:title"] == w["twitter:title"] == rezept[sp]["titel"]
    assert w["og:description"] == w["twitter:description"] == w["description"] == rezept["teilen"][sp]["beschreibung"]
    assert w["og:url"] == w["canonical"] == basis + url
    assert w["og:image"] == w["twitter:image"] == basis + rezept["teilen"]["bild_" + sp]
    assert w["twitter:card"] == "summary_large_image"
    assert w["og:locale"] == {"de": "de_DE", "en": "en_GB", "es": "es_ES"}[sp]


@pytest.mark.parametrize("sp", ["de", "en", "es"])
def test_vorschaubild_hat_richtiges_format(sp, rezept):
    bild = Image.open(ORDNER / rezept["teilen"]["bild_" + sp])
    assert bild.size == (1200, 630)
    assert bild.format == "JPEG"
    assert (ORDNER / rezept["teilen"]["bild_" + sp]).stat().st_size < 300_000


def test_englische_seite_startet_auf_englisch(page, server, netz):
    fehler = oeffnen(page, server, netz, "en.html")
    expect(en(page)).to_be_visible()
    expect(de(page)).to_be_hidden()
    assert fehler == []


def test_spanische_seite_startet_auf_spanisch(page, server, netz):
    fehler = oeffnen(page, server, netz, "es.html")
    expect(page.locator('.sprache[data-sprache="es"]')).to_be_visible()
    expect(de(page)).to_be_hidden()
    expect(en(page)).to_be_hidden()
    assert fehler == []


def test_spanische_einkaufsliste(page, server, netz, rezept):
    oeffnen(page, server, netz, "es.html")
    es = page.locator('.sprache[data-sprache="es"]')
    text = whatsapp_text(page, es)
    assert text.startswith("🛒 Lista de la compra: " + rezept["es"]["titel"])
    assert "3 huevos" in text
    assert text.endswith("Receta: " + rezept["website_url"] + "es.html")


def test_en_html_ist_aktuell(tmp_path):
    kopie = tmp_path / "projekt"
    shutil.copytree(ORDNER, kopie, ignore=shutil.ignore_patterns(".git", "tests", "__pycache__", ".pytest_cache"))
    erg = subprocess.run([sys.executable, str(kopie / "werkzeuge" / "bauen.py")], capture_output=True, text=True, cwd=kopie)
    assert erg.returncode == 0, erg.stderr
    for seite in ("en.html", "es.html"):
        neu = (kopie / seite).read_text(encoding="utf-8")
        assert neu == (ORDNER / seite).read_text(encoding="utf-8"), f"{seite} ist nicht aktuell: bitte python3 werkzeuge/bauen.py ausführen"


def test_menge_verdoppeln_und_vervierfachen(page, server, netz):
    oeffnen(page, server, netz)
    block = de(page)
    liste = block.locator(".einkauf li")
    block.locator('[data-mal="2"]').click()
    expect(block.locator('[data-mal="2"]')).to_have_attribute("aria-pressed", "true")
    expect(liste.nth(0)).to_have_text("250 g weiche Butter")
    expect(liste.nth(2)).to_have_text("6 Eier")
    expect(liste.nth(4)).to_have_text("4–6 EL Kakaopulver")
    expect(block.locator(".stuecke")).to_have_text("reicht für ca. 24 Stücke")
    assert "(Springform Ø 26 cm, 2×)" in whatsapp_text(page, block)
    # Menge und Backform wirken zusammen: 4× in 20 cm = 4 × 0,59
    block.locator('[data-mal="4"]').click()
    block.locator(".form-wahl").select_option("s20")
    expect(liste.nth(2)).to_have_text("7 Eier")
    page.reload()
    expect(en(page).locator('[data-mal="4"]')).to_have_attribute("aria-pressed", "true")
    block.locator('[data-mal="1"]').click()
    block.locator(".form-wahl").select_option("s26")
    expect(liste.nth(0)).to_have_text("125 g weiche Butter")
