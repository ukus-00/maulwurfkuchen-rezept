"""Prüft das Bau-Skript und die erzeugten Dateien (HTML, PDFs, QR-Code)."""
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest
from pypdf import PdfReader

from conftest import ORDNER


@pytest.fixture(scope="module")
def neu_gebaut(tmp_path_factory):
    """Baut alles in einer Kopie des Projekts, damit nichts im Original verändert wird."""
    kopie = tmp_path_factory.mktemp("bau") / "projekt"
    shutil.copytree(ORDNER, kopie, ignore=shutil.ignore_patterns(".git", "tests", "__pycache__", ".pytest_cache"))
    for skript in ("bauen.py", "aushang.py"):
        erg = subprocess.run([sys.executable, str(kopie / "werkzeuge" / skript)], capture_output=True, text=True, cwd=kopie)
        assert erg.returncode == 0, erg.stderr
    return kopie


@pytest.mark.parametrize("seite", ["index.html", "datenschutz.html"])
def test_index_html_ist_aktuell(neu_gebaut, seite):
    """Wer rezept.json oder rechtliches.json ändert, muss bauen.py laufen lassen. Sonst schlägt dieser Test fehl."""
    neu = (neu_gebaut / seite).read_text(encoding="utf-8")
    alt = (ORDNER / seite).read_text(encoding="utf-8")
    assert neu == alt, f"{seite} ist nicht aktuell: bitte python3 werkzeuge/bauen.py ausführen"


def pdf_text(pfad):
    return "\n".join(seite.extract_text() for seite in PdfReader(pfad).pages)


@pytest.mark.parametrize("datei,sp", [("rezept.pdf", "de"), ("recipe-en.pdf", "en"), ("receta-es.pdf", "es")])
def test_pdf_enthaelt_rezept(datei, sp, rezept):
    text = " ".join(pdf_text(ORDNER / datei).split())
    t = rezept[sp]
    assert t["titel"] in text
    assert t["zutaten_titel"] in text and t["schritte_titel"] in text
    for gruppe in t["zutaten"]:
        for zutat in gruppe["liste"]:
            assert " ".join(zutat.split()) in text, f"Zutat fehlt im PDF: {zutat}"
    assert len(PdfReader(ORDNER / datei).pages) <= 3


@pytest.mark.parametrize("datei", ["aushang.pdf", "aushang-a5.pdf"])
def test_aushang_hat_eine_seite(datei):
    seiten = PdfReader(ORDNER / datei).pages
    assert len(seiten) == 1


def test_aushang_formate():
    a4 = PdfReader(ORDNER / "aushang.pdf").pages[0].mediabox
    a5 = PdfReader(ORDNER / "aushang-a5.pdf").pages[0].mediabox
    assert (round(float(a4.width)), round(float(a4.height))) == (595, 842)
    assert (round(float(a5.width)), round(float(a5.height))) == (420, 595)


def qr_lesen(pfad):
    cv2 = pytest.importorskip("cv2")
    text, _, _ = cv2.QRCodeDetector().detectAndDecode(cv2.imread(str(pfad)))
    return text


def test_qr_code_fuehrt_zur_website(rezept):
    assert qr_lesen(ORDNER / "qr-code.png") == rezept["website_url"]


def test_neu_gebauter_qr_code_stimmt(neu_gebaut, rezept):
    assert qr_lesen(neu_gebaut / "qr-code.png") == rezept["website_url"]


class Verweise(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pfade = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        for feld in ("src", "href"):
            wert = a.get(feld)
            if wert and not wert.startswith(("http://", "https://", "#", "mailto:")):
                self.pfade.append("index.html" if wert == "./" else wert)


@pytest.mark.parametrize("seite", ["index.html", "en.html", "es.html", "admin.html", "datenschutz.html"])
def test_alle_lokalen_dateien_existieren(seite):
    p = Verweise()
    p.feed((ORDNER / seite).read_text(encoding="utf-8"))
    assert p.pfade
    # "spiel.js?v=1a2b3c4d": die Versionsnummer gehört nicht zum Dateinamen (siehe werkzeuge/bauen.py)
    fehlend = [x for x in p.pfade if not (ORDNER / x.split("?")[0]).is_file()]
    assert not fehlend, f"Fehlende Dateien in {seite}: {fehlend}"


@pytest.mark.parametrize("seite", ["index.html", "en.html", "es.html", "datenschutz.html"])
def test_versionsnummern_passen_zum_inhalt(seite):
    """Nach einem Update holt der Browser geänderte Dateien neu, statt alte aus seinem Speicher zu nehmen."""
    import hashlib
    import re
    html = (ORDNER / seite).read_text(encoding="utf-8")
    gefunden = re.findall(r'(?:src|href|data-orte)="([\w.-]+)\?v=(\w+)"', html)
    assert any(d == "style.css" for d, _ in gefunden)
    for datei, v in gefunden:
        assert v == hashlib.sha1((ORDNER / datei).read_bytes()).hexdigest()[:8], f"{datei}: python3 werkzeuge/bauen.py laufen lassen"
    ohne = re.findall(r'(?:src|href)="([\w-]+\.(?:js|css))"', html)
    assert ohne == [], f"Dateien ohne Versionsnummer in {seite}: {ohne}"


def test_admin_seite_ist_nicht_fuer_suchmaschinen():
    assert 'name="robots" content="noindex, nofollow"' in (ORDNER / "admin.html").read_text(encoding="utf-8")


def test_kein_geheimer_supabase_schluessel_im_code():
    """Nur der öffentliche 'publishable' Schlüssel darf auf der Website stehen."""
    for datei in ORDNER.glob("*.js"):
        inhalt = datei.read_text(encoding="utf-8")
        assert "sb_secret_" not in inhalt, datei.name
        assert "service_role" not in inhalt, datei.name
    einst = (ORDNER / "supabase-einstellungen.js").read_text(encoding="utf-8")
    assert "sb_publishable_" in einst


def test_html_wird_escaped(tmp_path):
    """Sonderzeichen wie < und & aus rezept.json dürfen nicht als HTML landen."""
    import json
    kopie = tmp_path / "projekt"
    shutil.copytree(ORDNER, kopie, ignore=shutil.ignore_patterns(".git", "tests", "__pycache__", ".pytest_cache", "fotos", "*.pdf"))
    r = json.loads((kopie / "rezept.json").read_text(encoding="utf-8"))
    r["de"]["schritte"][0] = "<script>alert(1)</script> & mehr"
    (kopie / "rezept.json").write_text(json.dumps(r, ensure_ascii=False), encoding="utf-8")
    erg = subprocess.run([sys.executable, str(kopie / "werkzeuge" / "bauen.py")], capture_output=True, text=True, cwd=kopie)
    assert erg.returncode == 0, erg.stderr
    html = (kopie / "index.html").read_text(encoding="utf-8")
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;alert(1)&lt;/script&gt; &amp; mehr" in html


def test_verantwortlicher_ist_ausgefuellt():
    """Name und E-Mail des Verantwortlichen müssen in rechtliches.json stehen."""
    import json
    a = json.loads((ORDNER / "rechtliches.json").read_text(encoding="utf-8"))["angaben"]
    assert a["name"].strip(), "Name fehlt in rechtliches.json"
    assert "@" in a["email"], "E-Mail fehlt in rechtliches.json"
    assert "<mark>" not in (ORDNER / "datenschutz.html").read_text(encoding="utf-8"), "Platzhalter in datenschutz.html"


def test_rechtsangaben_werden_escaped(tmp_path):
    import json
    kopie = tmp_path / "projekt"
    shutil.copytree(ORDNER, kopie, ignore=shutil.ignore_patterns(".git", "tests", "__pycache__", ".pytest_cache", "fotos", "*.pdf"))
    rl = json.loads((kopie / "rechtliches.json").read_text(encoding="utf-8"))
    rl["angaben"] = {"name": "Nico <b> & Co", "email": "a@b.de"}
    (kopie / "rechtliches.json").write_text(json.dumps(rl, ensure_ascii=False), encoding="utf-8")
    erg = subprocess.run([sys.executable, str(kopie / "werkzeuge" / "bauen.py")], capture_output=True, text=True, cwd=kopie)
    assert erg.returncode == 0, erg.stderr
    html = (kopie / "datenschutz.html").read_text(encoding="utf-8")
    assert "Nico &lt;b&gt; &amp; Co" in html and 'href="mailto:a@b.de"' in html
    assert "<mark>" not in html
