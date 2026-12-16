"""Prüft, dass der kurze Datenschutz-Hinweis im Seitenfuß und die Datenschutzerklärung
zur Website passen: alle Dienste und Funktionen genannt, im Browser sichtbar, verlinkt.

Wer einen neuen Dienst, eine neue Funktion mit Datenbank oder einen neuen
localStorage-Eintrag einbaut, muss ihn hier, im Hinweis (rezept.json) und in der
Datenschutzerklärung (rechtliches.json) ergänzen.
"""
import json
import re

import pytest
from playwright.sync_api import expect

from conftest import ORDNER

SPRACHEN = ("de", "en", "es")

# Was der kurze Hinweis (alle drei Teile zusammen) erwähnen muss.
PFLICHT_IM_HINWEIS = {
    "de": ["GoatCounter", "ohne Cookies", "Chatbot", "Browser", "Supabase", "Bewertungen",
           "Krümel-Jagd", "Nachbacker-Karte", "Web3Forms"],
    "en": ["GoatCounter", "without cookies", "chatbot", "browser", "Supabase", "Ratings",
           "Crumb Hunt", "bake-along map", "Web3Forms"],
    "es": ["GoatCounter", "sin cookies", "chatbot", "navegador", "Supabase", "valoraciones",
           "Caza de Migas", "mapa de reposteros", "Web3Forms"],
}

# Jeder localStorage-Eintrag der Seite und das Stichwort, mit dem er im Abschnitt
# "Speicherung in deinem Browser" der Datenschutzerklärung (DE) beschrieben ist.
SPEICHER = {
    "sprache": "Sprache",
    "design": "Design",
    "streusel": "Schokostreusel",
    "bewertung": "bewertet",
    "form": "Backform",
    "mal": "Menge",
    "einkauf": "abgehakt",
    "spiel-name": "Name",
    "spiel-rekord": "Rekord",
    "nachgebacken": "Nachbacker-Karte",
}


@pytest.fixture(scope="module")
def rechtliches():
    return json.loads((ORDNER / "rechtliches.json").read_text(encoding="utf-8"))


def hinweis(rezept, sp):
    t = rezept[sp]
    return " ".join([t["datenschutz"], t["datenschutz_db"], t["datenschutz_formular"]])


@pytest.mark.parametrize("sp", SPRACHEN)
def test_hinweis_nennt_alle_dienste_und_funktionen(rezept, sp):
    text = hinweis(rezept, sp)
    fehlt = [w for w in PFLICHT_IM_HINWEIS[sp] if w not in text]
    assert not fehlt, f"Im Datenschutz-Hinweis ({sp}) fehlt: {fehlt}"


@pytest.mark.parametrize("sp", SPRACHEN)
def test_hinweis_passt_zur_datenschutzerklaerung(rezept, rechtliches, sp):
    """Jeder im Hinweis genannte Dienst muss auch in der ausführlichen Erklärung stehen."""
    erklaerung = json.dumps(rechtliches[sp]["datenschutz"], ensure_ascii=False)
    for dienst in ("GoatCounter", "Supabase", "Web3Forms"):
        if dienst in hinweis(rezept, sp):
            assert dienst in erklaerung, f"{dienst} steht im Hinweis, aber nicht in der Datenschutzerklärung ({sp})"


@pytest.mark.parametrize("seite,sp", [("index.html", "de"), ("index.html", "en"), ("index.html", "es"), ("en.html", "en"), ("es.html", "es")])
def test_hinweis_steht_im_seitenfuss(rezept, rechtliches, seite, sp):
    html = (ORDNER / seite).read_text(encoding="utf-8")
    block = re.search(rf'<div class="sprache" lang="{sp}".*?<footer>(.*?)</footer>', html, re.S)
    assert block, f"Seitenfuß ({sp}) nicht gefunden in {seite}"
    fuss = block.group(1)
    for feld in ("datenschutz", "datenschutz_db", "datenschutz_formular"):
        assert rezept[sp][feld].replace("'", "&#x27;").replace('"', "&quot;") in fuss, f"{feld} fehlt im Seitenfuß von {seite}"
    assert f'<a href="datenschutz.html">{rechtliches[sp]["mehr_link"]}</a>' in fuss


def test_jeder_browser_speicher_ist_beschrieben(rechtliches):
    """Neue localStorage-Einträge müssen in der Datenschutzerklärung stehen (und hier in SPEICHER)."""
    code = (ORDNER / "werkzeuge" / "bauen.py").read_text(encoding="utf-8")
    code += "".join(p.read_text(encoding="utf-8") for p in ORDNER.glob("*.js"))
    gefunden = set(re.findall(r'(?:localStorage\.(?:set|get)Item|merke|lies)\("([a-z-]+)"', code))
    assert gefunden, "keine localStorage-Einträge gefunden, ist die Suche noch richtig?"
    unbekannt = gefunden - set(SPEICHER)
    assert not unbekannt, f"Neuer Browser-Speicher {unbekannt}: bitte in rechtliches.json beschreiben und in SPEICHER eintragen"
    abschnitt = next(a for a in rechtliches["de"]["datenschutz"]["abschnitte"] if "Browser" in a["titel"])
    text = " ".join(abschnitt["text"])
    fehlt = [k for k, wort in SPEICHER.items() if wort not in text]
    assert not fehlt, f"In 'Speicherung in deinem Browser' fehlt: {fehlt}"


def test_streusel_hinweis_auch_englisch(rechtliches):
    abschnitt = next(a for a in rechtliches["en"]["datenschutz"]["abschnitte"] if "browser" in a["titel"])
    text = " ".join(abschnitt["text"])
    for wort in ("language", "design", "sprinkles", "rated", "pan", "ticked", "record", "map"):
        assert wort in text, f"'{wort}' fehlt im englischen Abschnitt zur Browser-Speicherung"


def test_streusel_hinweis_auch_spanisch(rechtliches):
    abschnitt = next(a for a in rechtliches["es"]["datenschutz"]["abschnitte"] if "navegador" in a["titel"])
    text = " ".join(abschnitt["text"])
    for wort in ("idioma", "diseño", "virutas", "valorado", "molde", "marcaste", "récord", "mapa"):
        assert wort in text, f"'{wort}' fehlt im spanischen Abschnitt zur Browser-Speicherung"


def test_datenschutzerklaerung_hat_alle_sprachen(rechtliches):
    de = rechtliches["de"]["datenschutz"]["abschnitte"]
    for sp in SPRACHEN[1:]:
        x = rechtliches[sp]["datenschutz"]["abschnitte"]
        assert [len(a["text"]) for a in x] == [len(a["text"]) for a in de], f"{sp}: Abschnitte passen nicht zur deutschen Fassung"
        assert set(rechtliches[sp]) == set(rechtliches["de"]), sp


def test_datenschutzseite_auf_spanisch(page, server, netz, rechtliches):
    page.goto(server + "/datenschutz.html")
    page.click('[data-wahl="es"]')
    expect(page.locator('.sprache[data-sprache="es"] h1')).to_have_text(rechtliches["es"]["datenschutz"]["titel"])
    expect(page.locator('.sprache[data-sprache="de"]')).to_be_hidden()


# ---------- im Browser ----------

@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


def oeffnen(page, server, netz):
    netz.antwort("supabase.co/rest/v1/", body=[])
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(server + "/index.html")
    return fehler


@pytest.mark.parametrize("sp", SPRACHEN)
def test_alle_teile_des_hinweises_sind_sichtbar(page, server, netz, rezept, sp):
    """Mit eingerichtetem Supabase und Web3Forms erscheinen alle drei Teile."""
    fehler = oeffnen(page, server, netz)
    page.click(f'[data-wahl="{sp}"]')
    fuss = page.locator(f'.sprache[data-sprache="{sp}"] footer .datenschutz-kurz')
    expect(fuss).to_be_visible()
    for feld in ("datenschutz", "datenschutz_db", "datenschutz_formular"):
        expect(fuss).to_contain_text(rezept[sp][feld])
    assert fehler == []


def test_hinweis_ohne_dienste_bleibt_kurz(page, server, netz, rezept):
    """Ohne Supabase-/Web3Forms-Schlüssel werden die Teile dazu nicht angezeigt."""
    page.route("**/supabase-einstellungen.js*", lambda r: r.fulfill(content_type="text/javascript",
               body='window.SUPABASE_URL="HIER";window.SUPABASE_KEY="HIER";'))
    page.route("**/nachrichten-schluessel.js*", lambda r: r.fulfill(content_type="text/javascript",
               body='window.FORM_KEY="HIER";'))
    page.goto(server + "/index.html")
    fuss = page.locator('.sprache[data-sprache="de"] footer .datenschutz-kurz')
    expect(fuss).to_contain_text(rezept["de"]["datenschutz"])
    expect(fuss.locator(".nur-mit-db")).to_be_hidden()
    expect(fuss.locator(".nur-mit-formular")).to_be_hidden()


def test_link_im_hinweis_fuehrt_zur_datenschutzerklaerung(page, server, netz, rechtliches):
    oeffnen(page, server, netz)
    page.locator('.sprache[data-sprache="de"] footer .datenschutz-kurz').get_by_role("link", name=rechtliches["de"]["mehr_link"]).click()
    expect(page.locator('.sprache[data-sprache="de"] h1')).to_have_text(rechtliches["de"]["datenschutz"]["titel"])
