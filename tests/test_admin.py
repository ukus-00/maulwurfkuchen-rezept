"""Browser-Tests für den Admin-Bereich (admin.html), mit abgefangenem Supabase."""
import json

import pytest
from playwright.sync_api import expect

AUTH = "supabase.co/auth/v1/token"
REST = "supabase.co/rest/v1/bewertungen"

ZEILEN = [
    {"id": 2, "erstellt_am": "2026-12-12T19:30:00Z", "sterne": 5, "kommentar": "<b>Top</b>", "sprache": "de"},
    {"id": 1, "erstellt_am": "2026-12-12T18:00:00Z", "sterne": 2, "kommentar": None, "sprache": "en"},
]


@pytest.fixture
def anmelden(page, server, netz):
    def los(zeilen=ZEILEN):
        netz.antwort(AUTH, body={"access_token": "t1", "refresh_token": "r1", "user": {"email": "nico@example.org"}})
        netz.antwort(REST, body=zeilen)
        page.goto(server + "/admin.html")
        page.fill('input[name="email"]', "nico@example.org")
        page.fill('input[name="password"]', "geheim")
        page.click("#login-form button")
        expect(page.locator("#bereich")).to_be_visible()
    return los


def test_falsches_passwort(page, server, netz):
    netz.antwort(AUTH, status=400, body={"error": "invalid_grant"})
    page.goto(server + "/admin.html")
    expect(page.locator("#bereich")).to_be_hidden()
    page.fill('input[name="email"]', "nico@example.org")
    page.fill('input[name="password"]', "falsch")
    page.click("#login-form button")
    expect(page.locator("#login-fehler")).to_contain_text("Anmeldung fehlgeschlagen")
    expect(page.locator("#bereich")).to_be_hidden()


def test_uebersicht_nach_anmeldung(page, anmelden, netz):
    anmelden()
    expect(page.locator("#angemeldet")).to_have_text("Angemeldet als nico@example.org")
    expect(page.locator("#k-anzahl")).to_have_text("2")
    expect(page.locator("#k-schnitt")).to_have_text("3,5 ★")
    expect(page.locator("#k-kommentare")).to_have_text("1")
    expect(page.locator(".eintrag")).to_have_count(2)
    expect(page.locator("#verteilung .balken")).to_have_count(5)
    get = netz.an(REST)[0]
    assert get["methode"] == "GET"
    assert json.loads(page.evaluate("sessionStorage.getItem('admin-sitzung')"))["token"] == "t1"


def test_kommentar_wird_nicht_als_html_ausgefuehrt(page, anmelden):
    anmelden()
    expect(page.locator(".eintrag .kommentar").first).to_have_text("<b>Top</b>")
    expect(page.locator(".eintrag .kommentar b")).to_have_count(0)


def test_keine_bewertungen(page, anmelden):
    anmelden([])
    expect(page.locator("#k-anzahl")).to_have_text("0")
    expect(page.locator("#k-schnitt")).to_have_text("–")
    expect(page.locator("#liste")).to_contain_text("Noch keine Bewertungen")


def test_loeschen_braucht_zwei_klicks(page, anmelden, netz):
    anmelden()
    netz.antwort(REST + "?id=eq.2", status=204)
    knopf = page.locator('.loeschen[data-id="2"]')
    knopf.click()
    expect(knopf).to_have_text("Wirklich löschen?")
    assert [a for a in netz.anfragen if a["methode"] == "DELETE"] == []
    knopf.click()
    page.wait_for_timeout(300)
    loesch = [a for a in netz.anfragen if a["methode"] == "DELETE"]
    assert len(loesch) == 1 and loesch[0]["url"].endswith("bewertungen?id=eq.2")


def test_abgelaufenes_token_wird_erneuert(page, anmelden, netz):
    anmelden()
    netz.antwort(REST, status=401, body={})
    zaehler = {"n": 0}

    def neu(route):
        zaehler["n"] += 1
        if zaehler["n"] == 1:
            return route.fulfill(status=401, body="{}")
        return route.fulfill(status=200, content_type="application/json", body=json.dumps(ZEILEN[:1]))
    page.route("**/rest/v1/bewertungen?select=*", neu)
    page.click("#neu-laden")
    expect(page.locator("#k-anzahl")).to_have_text("1")
    refresh = [a for a in netz.an(AUTH) if "refresh_token" in a["url"]]
    assert len(refresh) == 1


def test_abmelden(page, anmelden, netz):
    anmelden()
    page.click("#abmelden")
    expect(page.locator("#login-fehler")).to_have_text("Du bist abgemeldet.")
    assert page.evaluate("sessionStorage.getItem('admin-sitzung')") is None
    page.reload()
    expect(page.locator("#login")).to_be_visible()


def test_bestenliste_im_admin_bereich(page, anmelden, netz):
    netz.antwort("supabase.co/rest/v1/highscores", body=[
        {"id": 7, "erstellt_am": "2026-12-16T18:00:00Z", "name": "<i>Anna</i>", "punkte": 42, "sprache": "de"},
    ])
    anmelden()
    liste = page.locator("#spiel-liste")
    expect(liste).to_contain_text("1. <i>Anna</i> · 42 Krümel")
    assert liste.locator("i").count() == 0
    netz.antwort("supabase.co/rest/v1/highscores?id=eq.7", status=204)
    knopf = liste.locator('.loeschen[data-id="7"]')
    knopf.click()
    knopf.click()
    page.wait_for_timeout(300)
    loesch = [a for a in netz.anfragen if a["methode"] == "DELETE"]
    assert len(loesch) == 1 and loesch[0]["url"].endswith("highscores?id=eq.7")


def test_bestenliste_freigeben(page, anmelden, netz):
    netz.antwort("supabase.co/rest/v1/highscores", body=[
        {"id": 9, "erstellt_am": "2026-12-17T10:00:00Z", "name": "Fake", "punkte": 180, "sprache": "de", "freigegeben": True},
        {"id": 8, "erstellt_am": "2026-12-17T09:00:00Z", "name": "Kim", "punkte": 55, "sprache": "de", "freigegeben": False},
        {"id": 7, "erstellt_am": "2026-12-16T18:00:00Z", "name": "Anna", "punkte": 42, "sprache": "de", "freigegeben": True},
    ])
    anmelden()
    liste = page.locator("#spiel-liste")
    eintraege = liste.locator(".eintrag")
    expect(eintraege.nth(0)).to_contain_text("unmöglich viele Punkte")
    expect(eintraege.nth(1)).to_contain_text("Kim · 55 Krümel wartet auf Freigabe")
    # Platz 1 ist Anna: Kim wartet noch und Fake hat unmögliche Punkte.
    expect(eintraege.nth(2)).to_contain_text("1. Anna · 42 Krümel")
    expect(page.locator("#spiel-zahl")).to_have_text("1 Eintrag wartet auf deine Freigabe.")
    expect(liste.locator('.freigabe[data-id="7"]')).to_have_text("Verbergen")
    netz.antwort("supabase.co/rest/v1/highscores?id=eq.8", status=204)
    liste.locator('.freigabe[data-id="8"]').click()
    page.wait_for_timeout(300)
    patch = [a for a in netz.anfragen if a["methode"] == "PATCH"]
    assert len(patch) == 1 and patch[0]["url"].endswith("highscores?id=eq.8")
    assert json.loads(patch[0]["daten"]) == {"freigegeben": True}


def test_bestenliste_freigabe_fehlt_noch_in_supabase(page, anmelden, netz):
    netz.antwort("supabase.co/rest/v1/highscores", body=[
        {"id": 7, "erstellt_am": "2026-12-16T18:00:00Z", "name": "Anna", "punkte": 42, "sprache": "de"},
    ])
    anmelden()
    expect(page.locator("#spiel-fehler")).to_contain_text("noch einmal ausführen")
    assert page.locator("#spiel-liste .freigabe").count() == 0


def test_bestenliste_fehlt_noch(page, anmelden):
    anmelden()
    expect(page.locator("#spiel-fehler")).to_contain_text("supabase-highscore.sql")


def test_nachbacker_karte_im_admin_bereich(page, anmelden, netz):
    netz.antwort("supabase.co/rest/v1/nachbacker", body=[
        {"id": 4, "erstellt_am": "2026-12-16T18:00:00Z", "stadt": "<i>Köln</i>", "sprache": "de"},
        {"id": 3, "erstellt_am": "2026-12-16T17:00:00Z", "stadt": "Berlin", "sprache": "en"},
    ])
    anmelden()
    liste = page.locator("#karte-liste")
    expect(liste.locator(".eintrag")).to_have_count(2)
    expect(liste).to_contain_text("<i>Köln</i>")
    assert liste.locator("i").count() == 0
    expect(page.locator("#karte-zahl")).to_have_text("2 Einträge an 2 Orten.")
    netz.antwort("supabase.co/rest/v1/nachbacker?id=eq.4", status=204)
    knopf = liste.locator('.loeschen[data-id="4"]')
    knopf.click()
    expect(knopf).to_have_text("Wirklich löschen?")
    knopf.click()
    page.wait_for_timeout(300)
    loesch = [a for a in netz.anfragen if a["methode"] == "DELETE"]
    assert len(loesch) == 1 and loesch[0]["url"].endswith("nachbacker?id=eq.4")


def test_nachbacker_karte_fehlt_noch(page, anmelden):
    anmelden()
    expect(page.locator("#karte-fehler")).to_contain_text("supabase-nachbacker.sql")
