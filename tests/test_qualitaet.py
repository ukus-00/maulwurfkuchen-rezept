"""Übergreifende Prüfungen: Datenschutz, Barrierefreiheit, Ladezeit, Datenbank-Regeln
und dass alle Unterseiten (en.html, datenschutz.html, admin.html) fehlerfrei laufen."""
import re
from html.parser import HTMLParser
from urllib.parse import urlparse

import pytest
from playwright.sync_api import expect

from conftest import ORDNER

SEITEN = ["index.html", "en.html", "es.html", "datenschutz.html", "admin.html"]

# Jeder Dienst, mit dem die Website im Browser spricht, muss hier stehen
# UND in der Datenschutzerklärung erwähnt werden.
ERLAUBTE_DIENSTE = {
    "supabase.co": "Supabase",
    "gc.zgo.at": "GoatCounter",
    "goatcounter.com": "GoatCounter",
    "api.web3forms.com": "Web3Forms",
}


def dienst(url):
    host = urlparse(url).hostname or ""
    for teil, name in ERLAUBTE_DIENSTE.items():
        if host == teil or host.endswith("." + teil):
            return name
    return None


def oeffnen(page, server, netz, seite):
    netz.antwort("supabase.co/rest/v1/rpc/bewertung_statistik", body=[{"anzahl": 2, "durchschnitt": 4.5}])
    fehler = []
    page.on("pageerror", lambda e: fehler.append(str(e)))
    page.goto(f"{server}/{seite}")
    page.wait_for_load_state("load")
    return fehler


@pytest.fixture
def browser_context_args(browser_context_args):
    return {**browser_context_args, "locale": "de-DE"}


@pytest.mark.parametrize("seite", SEITEN)
def test_seite_laedt_ohne_javascript_fehler(page, server, netz, seite):
    fehler = oeffnen(page, server, netz, seite)
    expect(page.locator("h1:visible").first).to_be_visible()
    assert fehler == [], f"JavaScript-Fehler auf {seite}: {fehler}"


@pytest.mark.parametrize("seite", SEITEN)
def test_nur_erlaubte_dienste_werden_kontaktiert(page, server, netz, seite):
    """Die Seite darf keine fremden Server (z. B. Google Fonts) ansprechen, die nicht in der Datenschutzerklärung stehen."""
    oeffnen(page, server, netz, seite)
    page.wait_for_timeout(500)
    fremd = sorted({a["url"] for a in netz.anfragen if not dienst(a["url"])})
    assert fremd == [], f"{seite} spricht nicht erlaubte Server an: {fremd}"


def test_alle_dienste_stehen_in_der_datenschutzerklaerung():
    text = (ORDNER / "datenschutz.html").read_text(encoding="utf-8")
    for name in set(ERLAUBTE_DIENSTE.values()) | {"GitHub"}:
        assert name in text, f"{name} fehlt in der Datenschutzerklärung (rechtliches.json)"


@pytest.mark.parametrize("breite", [320, 375])
@pytest.mark.parametrize("seite", SEITEN)
def test_handy_ansicht_ohne_seitliches_scrollen(browser, server, seite, breite):
    """320 Pixel = kleine Handys (z. B. iPhone SE), 375 Pixel = übliche Handys."""
    ctx = browser.new_context(viewport={"width": breite, "height": 740}, locale="de-DE", is_mobile=True, has_touch=True)
    page = ctx.new_page()
    page.route("**/*", lambda r: r.continue_() if r.request.url.startswith(server) else r.fulfill(status=503))
    page.goto(f"{server}/{seite}")
    gemessen = page.evaluate("document.documentElement.scrollWidth")
    ctx.close()
    assert gemessen <= breite, f"{seite} ist auf einem {breite}px-Handy {gemessen}px breit"


class Html(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ohne_alt = []
        self.ids = set()
        self.anker = []
        self.lang = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "img" and a.get("alt") is None:
            self.ohne_alt.append(a.get("src"))
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "a" and (a.get("href") or "").startswith("#") and len(a["href"]) > 1:
            self.anker.append(a["href"][1:])


def lesen(seite):
    p = Html()
    p.feed((ORDNER / seite).read_text(encoding="utf-8"))
    return p


@pytest.mark.parametrize("seite", SEITEN)
def test_bilder_haben_beschreibung_und_sprache_ist_gesetzt(seite):
    """Wichtig für Screenreader: jedes Bild braucht einen alt-Text, jede Seite eine Sprache."""
    p = lesen(seite)
    assert p.ohne_alt == [], f"Bilder ohne alt-Text in {seite}: {p.ohne_alt}"
    assert p.lang in ("de", "en", "es"), f"{seite} hat keine Sprache im <html>-Tag"


@pytest.mark.parametrize("seite", SEITEN)
def test_sprungmarken_fuehren_zu_einem_ziel(seite):
    p = lesen(seite)
    fehlend = [x for x in p.anker if x not in p.ids]
    assert fehlend == [], f"Links ins Leere in {seite}: {fehlend}"


def test_fotos_sind_klein_genug_fuer_das_handy():
    """Gäste laden die Seite über mobile Daten: einzelne Fotos höchstens 500 KB, alles zusammen höchstens 3 MB."""
    dateien = list((ORDNER / "fotos").glob("*.jpg")) + list((ORDNER / "schriften").glob("*.woff2"))
    dateien += [ORDNER / "kaos-logo.png", ORDNER / "nico.jpg"]
    zu_gross = [f"{d.name} ({d.stat().st_size // 1024} KB)" for d in dateien
                if d.suffix == ".jpg" and d.stat().st_size > 500 * 1024]
    assert zu_gross == [], f"Zu große Fotos: {zu_gross}"
    gesamt = sum(d.stat().st_size for d in dateien)
    assert gesamt <= 3 * 1024 * 1024, f"Bilder und Schriften zusammen {gesamt // 1024} KB"


def test_eigene_adresse_passt_zum_qr_code(rezept):
    """CNAME (Adresse bei GitHub Pages) und die Adresse im QR-Code müssen übereinstimmen."""
    cname = (ORDNER / "CNAME").read_text(encoding="utf-8").strip()
    assert urlparse(rezept["website_url"]).hostname == cname


def sql(datei):
    text = (ORDNER / "werkzeuge" / datei).read_text(encoding="utf-8").lower()
    return re.sub(r"--[^\n]*", "", text)


def test_datenbank_alle_tabellen_sind_geschuetzt():
    """Jede Tabelle braucht Row Level Security, sonst könnte jeder alles lesen."""
    text = sql("supabase-einrichtung.sql") + sql("supabase-admin.sql")
    tabellen = re.findall(r"create table if not exists (public\.\w+)", text)
    assert tabellen
    for t in tabellen:
        assert f"alter table {t} enable row level security" in text, f"{t} ohne Row Level Security"


def test_datenbank_gaeste_duerfen_nur_bewerten():
    """Anonyme Besucher dürfen Bewertungen nur hinzufügen, nicht lesen, ändern oder löschen."""
    text = sql("supabase-einrichtung.sql") + sql("supabase-admin.sql")
    assert "grant all" not in text
    for recht in re.findall(r"grant ([\w ,]+) on public\.bewertungen to anon", text):
        assert recht.strip() == "insert", f"Gäste haben zu viele Rechte: {recht}"
    for befehl in ("select", "update", "delete"):
        assert not re.search(rf"for {befehl}\s+to anon", text), f"Gäste dürfen {befehl}"


def test_kommentar_laenge_passt_zur_datenbank():
    """Das Textfeld für Kommentare darf nicht mehr Zeichen erlauben als die Datenbank speichert."""
    grenze = int(re.search(r"char_length\(kommentar\) <= (\d+)", sql("supabase-einrichtung.sql")).group(1))
    for seite in ("index.html", "en.html", "es.html"):
        html = (ORDNER / seite).read_text(encoding="utf-8")
        felder = re.findall(r'<textarea name="kommentar" maxlength="(\d+)"', html)
        assert felder and all(int(f) <= grenze for f in felder), seite


def test_tempolimit_schuetzt_alle_gaeste_tabellen():
    """Jede Tabelle, in die Gäste schreiben dürfen, braucht das Tempolimit gegen Massen-Einträge."""
    tempo = sql("supabase-tempolimit.sql")
    alle = "".join(sql(f) for f in ("supabase-einrichtung.sql", "supabase-highscore.sql", "supabase-nachbacker.sql"))
    gaeste_tabellen = set(re.findall(r"grant insert[^;]* on (public\.\w+) to anon", alle))
    assert gaeste_tabellen == {"public.bewertungen", "public.highscores", "public.nachbacker"}
    for t in gaeste_tabellen:
        assert re.search(rf"before insert on {t}\s+for each row execute function public\.tempolimit_pruefen\('\d+', '\d+'\)", tempo), \
            f"{t} ohne Tempolimit"


def test_tempolimit_tabellen_sind_von_aussen_gesperrt():
    """Zähl-Tabellen und Mail-Kontingent darf kein Besucher lesen oder aufrufen."""
    tempo = sql("supabase-tempolimit.sql")
    for t in re.findall(r"create table if not exists (public\.\w+)", tempo):
        assert f"alter table {t} enable row level security" in tempo, f"{t} ohne Row Level Security"
        assert f"revoke all on {t} from anon, authenticated" in tempo, f"{t} nicht gesperrt"
    assert "grant all" not in tempo
    assert not re.search(r"grant [^;]* to [^;]*\banon\b", tempo), "Gäste bekommen Rechte"
    assert "grant execute on function public.mail_kontingent() to service_role" in tempo
