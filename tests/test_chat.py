"""Browser-Tests für den Rezept-Chatbot (Maulwurf / Mole).

Die Edge Function "maulwurf-chat" wird nicht wirklich aufgerufen: die Anfragen werden
abgefangen (siehe conftest.py), es entstehen also keine Kosten bei Anthropic.
"""
import json

import pytest
from playwright.sync_api import expect

from conftest import ORDNER

CHAT = "supabase.co/functions/v1/maulwurf-chat"
SUPA = "supabase.co/rest/v1/"


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


def oeffnen(page, server, netz, chat_an=True, antwort=None, status=200):
    netz.antwort(SUPA + "rpc/bewertung_statistik", body=[{"anzahl": 0, "durchschnitt": None}])
    netz.antwort(CHAT, status=status, body=antwort if antwort is not None else {"antwort": "Sahnesteif hält die Sahne fest."})
    einstellungen = (ORDNER / "supabase-einstellungen.js").read_text(encoding="utf-8")
    if chat_an:
        einstellungen = einstellungen.replace("window.MAULWURF_CHAT = false;", "window.MAULWURF_CHAT = true;")
    page.route("**/supabase-einstellungen.js",
               lambda route: route.fulfill(status=200, content_type="text/javascript", body=einstellungen))
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(server + "/index.html")
    return fehler


def chat(page, sp="de"):
    return page.locator(f'.chat[data-sprache="{sp}"]')


def test_chat_ist_aus_solange_nicht_eingeschaltet(page, server, netz):
    oeffnen(page, server, netz, chat_an=False)
    expect(chat(page)).to_be_hidden()
    assert "window.MAULWURF_CHAT = false;" in (ORDNER / "supabase-einstellungen.js").read_text(encoding="utf-8")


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


def test_frage_wird_beantwortet(page, server, netz):
    oeffnen(page, server, netz)
    c = chat(page)
    c.locator(".chat-knopf").click()
    c.locator(".chat-form input").fill("Was ist Sahnesteif?")
    c.locator(".chat-form button").click()
    expect(c.locator(".chat-msg.gast")).to_have_text(["Was ist Sahnesteif?"])
    expect(c.locator(".chat-msg.bot").last).to_have_text("Sahnesteif hält die Sahne fest.")
    anfrage = netz.an(CHAT)[0]
    assert anfrage["methode"] == "POST"
    daten = json.loads(anfrage["daten"])
    assert daten == {"sprache": "de", "nachrichten": [{"rolle": "user", "text": "Was ist Sahnesteif?"}]}
    # Die Frage wird anonym gezählt.
    gc = page.evaluate("window.__gc")
    assert any(x["path"] == "chat-frage-de" for x in gc)


def test_gespraech_wird_mitgeschickt(page, server, netz):
    oeffnen(page, server, netz)
    c = chat(page)
    c.locator(".chat-knopf").click()
    c.locator(".chat-vorschlaege button").first.click()
    expect(c.locator(".chat-msg.bot")).to_have_count(2)
    expect(c.locator(".chat-vorschlaege")).to_be_hidden()
    c.locator(".chat-form input").fill("Und für die halbe Menge?")
    c.locator(".chat-form input").press("Enter")
    expect(c.locator(".chat-msg.bot")).to_have_count(3)
    daten = json.loads(netz.an(CHAT)[1]["daten"])
    assert [n["rolle"] for n in daten["nachrichten"]] == ["user", "assistant", "user"]


def test_antwort_wird_nicht_als_html_eingefuegt(page, server, netz):
    oeffnen(page, server, netz, antwort={"antwort": "<img src=x onerror=alert(1)>"})
    c = chat(page)
    c.locator(".chat-knopf").click()
    c.locator(".chat-form input").fill("Test")
    c.locator(".chat-form input").press("Enter")
    expect(c.locator(".chat-msg.bot").last).to_have_text("<img src=x onerror=alert(1)>")
    assert c.locator(".chat-verlauf img").count() == 0


def test_fehler_wird_freundlich_angezeigt(page, server, netz, rezept):
    oeffnen(page, server, netz, antwort={"fehler": "server"}, status=502)
    c = chat(page)
    c.locator(".chat-knopf").click()
    c.locator(".chat-form input").fill("Hallo?")
    c.locator(".chat-form input").press("Enter")
    expect(c.locator(".chat-msg.fehler")).to_have_text(rezept["de"]["chat_fehler"])
    expect(c.locator(".chat-form input")).to_be_enabled()


def test_zu_viele_fragen(page, server, netz, rezept):
    oeffnen(page, server, netz, antwort={"fehler": "zu_viele"}, status=429)
    c = chat(page)
    c.locator(".chat-knopf").click()
    c.locator(".chat-form input").fill("Noch eine Frage")
    c.locator(".chat-form input").press("Enter")
    expect(c.locator(".chat-msg.fehler")).to_have_text(rezept["de"]["chat_zu_viele"])


def test_chat_schliessen(page, server, netz):
    oeffnen(page, server, netz)
    c = chat(page)
    c.locator(".chat-knopf").click()
    expect(c.locator(".chat-fenster")).to_be_visible()
    c.locator(".chat-zu").click()
    expect(c.locator(".chat-fenster")).to_be_hidden()
    expect(c.locator(".chat-knopf")).to_be_visible()
