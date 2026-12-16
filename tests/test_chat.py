"""Tests für den Rezept-Chatbot (Maulwurf / Mole / Topo).

Der Bot läuft komplett im Browser (maulwurf.js + faq.json), ohne KI und ohne Server.
"""
import json

import pytest
from playwright.sync_api import expect

from conftest import ORDNER

SUPA = "supabase.co/rest/v1/"


@pytest.fixture(scope="module")
def faq():
    return json.loads((ORDNER / "faq.json").read_text(encoding="utf-8"))


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


def oeffnen(page, server, netz):
    netz.antwort(SUPA + "rpc/bewertung_statistik", body=[{"anzahl": 0, "durchschnitt": None}])
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(server + "/index.html")
    return fehler


def chat(page, sp="de"):
    return page.locator(f'.chat[data-sprache="{sp}"]')


def fragen(page, text, sp="de"):
    c = chat(page, sp)
    if c.locator(".chat-fenster").is_hidden():
        c.locator(".chat-knopf").click()
    vorher = c.locator(".chat-msg.bot").count()
    c.locator(".chat-form input").fill(text)
    c.locator(".chat-form input").press("Enter")
    expect(c.locator(".chat-msg.bot")).to_have_count(vorher + 1)
    return c.locator(".chat-msg.bot").last.text_content()


def antwort(page, text, sp="de"):
    return page.evaluate("([t, sp]) => window.maulwurfAntwort(t, sp)", [text, sp])


# ---------- faq.json ----------

def test_faq_hat_beide_sprachen(faq):
    ids = [e["id"] for e in faq["eintraege"]]
    assert len(ids) == len(set(ids)), "doppelte id in faq.json"
    for e in faq["eintraege"]:
        for sp in ("de", "en", "es"):
            x = e[sp]
            assert x["frage"].strip() and x["antwort"].strip() and x["stichworte"], f'{e["id"]}.{sp}'
            assert all(s == s.lower() for s in x["stichworte"]), f'{e["id"]}.{sp}: Stichworte bitte klein'
    assert set(faq["texte"]["de"]) == set(faq["texte"]["en"]) == set(faq["texte"]["es"])
    assert faq["woerter"]["menge_es"]


# ---------- Oberfläche ----------

def test_maulwurf_auf_deutsch_mole_auf_englisch(page, server, netz, rezept):
    fehler = oeffnen(page, server, netz)
    knopf = chat(page).locator(".chat-knopf")
    expect(knopf).to_have_text(rezept["de"]["chat_knopf"])
    knopf.click()
    expect(chat(page).locator(".chat-kopf strong")).to_have_text("Maulwurf")
    page.click('[data-wahl="en"]')
    expect(chat(page)).to_be_hidden()
    chat(page, "en").locator(".chat-knopf").click()
    expect(chat(page, "en").locator(".chat-kopf strong")).to_have_text("Mole")
    assert fehler == []


def test_frage_bleibt_auf_dem_geraet(page, server, netz):
    oeffnen(page, server, netz)
    vorher = len(netz.anfragen)
    text = fragen(page, "Was ist Sahnesteif?")
    assert "Sahnefestiger" in text
    # Keine Anfrage ins Internet, nur die Anzahl wird (anonym) gezählt.
    assert len(netz.anfragen) == vorher
    gc = page.evaluate("window.__gc")
    assert [x["path"] for x in gc if x["path"].startswith("chat")] == ["chat-frage-de"]


def test_vorschlag_antippen(page, server, netz, rezept):
    oeffnen(page, server, netz)
    c = chat(page)
    c.locator(".chat-knopf").click()
    c.locator(".chat-vorschlaege button").first.click()
    expect(c.locator(".chat-msg.gast")).to_have_text([rezept["de"]["chat_beispiele"][0]])
    expect(c.locator(".chat-msg.bot")).to_have_count(2)
    expect(c.locator(".chat-vorschlaege")).to_be_hidden()


def test_unbekannte_frage(page, server, netz, faq):
    oeffnen(page, server, netz)
    text = fragen(page, "Wer wird Fußballweltmeister?")
    assert text == faq["texte"]["de"]["unbekannt"]
    expect(chat(page).locator(".chat-vorschlaege")).to_be_visible()
    assert "chat-unbeantwortet-de" in [x["path"] for x in page.evaluate("window.__gc")]


def test_eingabe_wird_nicht_als_html_eingefuegt(page, server, netz):
    oeffnen(page, server, netz)
    fragen(page, "<img src=x onerror=alert(1)>")
    expect(chat(page).locator(".chat-msg.gast").last).to_have_text("<img src=x onerror=alert(1)>")
    assert chat(page).locator(".chat-verlauf img").count() == 0


def test_chat_schliessen(page, server, netz):
    oeffnen(page, server, netz)
    c = chat(page)
    c.locator(".chat-knopf").click()
    expect(c.locator(".chat-fenster")).to_be_visible()
    c.locator(".chat-zu").click()
    expect(c.locator(".chat-fenster")).to_be_hidden()
    expect(c.locator(".chat-knopf")).to_be_visible()


# ---------- Antworten ----------

@pytest.mark.parametrize("frage,sp,erwartet", [
    ("Wie viel Zucker?", "de", "120 g Zucker"),
    ("Wie viele Eier brauche ich?", "de", "3 Eier"),
    ("Wie viel Sahnesteif?", "de", "3 Packungen Sahnesteif"),
    ("How much flour?", "en", "150 g flour"),
    ("How many eggs?", "en", "3 eggs"),
    ("¿Cuánta harina?", "es", "150 g de harina"),
    ("¿Cuántos huevos necesito?", "es", "3 huevos"),
    ("¿Cuánta mantequilla?", "es", "125 g de mantequilla blanda"),
])
def test_mengenfragen(page, server, netz, frage, sp, erwartet):
    oeffnen(page, server, netz)
    assert erwartet in antwort(page, frage, sp)


@pytest.mark.parametrize("frage,sp,stichwort", [
    ("Was bedeutet EL?", "de", "Esslöffel"),
    ("Schlagobers?", "de", "Österreich"),
    ("Wie lange muss der Kuchen kühlen?", "de", "30 Minuten"),
    ("Wie lange ist der Kuchen haltbar?", "de", "1–2 Tage"),
    ("Ist das glutenfrei?", "de", "Gluten"),
    ("Kann ich statt Butter Margarine nehmen?", "de", "Margarine"),
    ("Bananen halbieren?", "de", "Länge nach"),
    ("What is Sahnesteif?", "en", "stabiliser"),
    ("Oven temperature in Fahrenheit?", "en", "350 °F"),
    ("Can I get the amounts in cups?", "en", "cup"),
    ("¿Qué es Sahnesteif?", "es", "estabilizante"),
    ("¿Cuánto tiempo tiene que enfriarse la tarta?", "es", "30 minutos"),
    ("¿A qué temperatura se hornea?", "es", "180 °C"),
    ("¿Es apta para intolerantes a la lactosa?", "es", "gluten"),
    ("¿Puedo usar margarina en vez de mantequilla?", "es", "margarina"),
    ("¿Cuánto tiempo se conserva?", "es", "1–2 días"),
    ("¿Por qué se llama tarta topo?", "es", "topera"),
])
def test_faq_antworten(page, server, netz, frage, sp, stichwort):
    oeffnen(page, server, netz)
    assert stichwort in antwort(page, frage, sp)


def test_umrechnung_auf_kleinere_form(page, server, netz):
    oeffnen(page, server, netz)
    text = antwort(page, "Mengen für eine 20-cm-Form?", "de")
    assert "20-cm-Form" in text and "0,59" in text
    assert "- 70 g Zucker" in text and "- 2 Eier" in text and "- 1 Prise Salz" in text
    en = antwort(page, "Amounts for a 9 inch pan?", "en")
    assert "23 cm" in en and "- 95 g sugar" in en


def test_umrechnung_einzelne_zutat_und_gleiche_form(page, server, netz, faq):
    oeffnen(page, server, netz)
    text = antwort(page, "Wie viel Zucker für die doppelte Menge?", "de")
    assert "- 240 g Zucker" in text and "Mehl" not in text
    assert "75 g flour" in antwort(page, "half the recipe", "en")
    assert antwort(page, "Ich habe eine 26 cm Form", "de") == faq["texte"]["de"]["gleich"]


def test_topo_rechnet_auf_spanisch_um(page, server, netz, faq):
    oeffnen(page, server, netz)
    text = antwort(page, "¿Cantidades para un molde de 20 cm?", "es")
    assert "un molde de 20 cm" in text and "0,59" in text
    assert "- 70 g de azúcar" in text and "- 2 huevos" in text and "- 1 pizca de sal" in text
    assert "- 75 g de harina" in antwort(page, "la mitad de la receta", "es")
    assert "- 240 g de azúcar" in antwort(page, "¿Cuánto azúcar para el doble?", "es")
    assert antwort(page, "Tengo un molde de 26 cm", "es") == faq["texte"]["es"]["gleich"]


def test_topo_auf_spanisch(page, server, netz, rezept, faq):
    fehler = oeffnen(page, server, netz)
    page.click('[data-wahl="es"]')
    c = chat(page, "es")
    expect(c.locator(".chat-knopf")).to_have_text(rezept["es"]["chat_knopf"])
    c.locator(".chat-knopf").click()
    expect(c.locator(".chat-kopf strong")).to_have_text("Topo")
    expect(c.locator(".chat-vorschlaege button")).to_have_text(rezept["es"]["chat_beispiele"])
    # Jede Beispielfrage muss eine Antwort bekommen.
    for frage in rezept["es"]["chat_beispiele"]:
        assert antwort(page, frage, "es"), frage
    assert "estabilizante" in fragen(page, "¿Qué es Sahnesteif?", "es")
    assert fehler == []
