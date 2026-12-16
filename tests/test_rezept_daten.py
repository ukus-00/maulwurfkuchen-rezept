"""Prüft, dass rezept.json vollständig ist und alle Dateien existieren."""
from conftest import ORDNER

SPRACHEN = ("de", "en", "es")


def test_alle_sprachen_haben_dieselben_felder(rezept):
    for sp in SPRACHEN[1:]:
        assert set(rezept["de"]) == set(rezept[sp]), sp
        assert set(rezept["de"]["spiel"]) == set(rezept[sp]["spiel"]), sp
        assert set(rezept["de"]["karte"]) == set(rezept[sp]["karte"]), sp
        assert set(rezept["rechner"]["de"]) == set(rezept["rechner"][sp]), sp
        assert set(rezept["teilen"]["de"]) == set(rezept["teilen"][sp]), sp


def test_pflichtfelder_sind_gefuellt(rezept):
    for feld in ("website_url", "quelle_url", "quelle_name"):
        assert rezept[feld].strip(), feld
    for sp in SPRACHEN:
        t = rezept[sp]
        for feld in ("titel", "untertitel", "knopf_pdf", "zutaten_titel", "schritte_titel"):
            assert t[feld].strip(), f"{sp}.{feld}"
        assert t["schritte"], f"{sp}: keine Zubereitungsschritte"
        assert t["zutaten"], f"{sp}: keine Zutaten"
        for gruppe in t["zutaten"]:
            assert gruppe["gruppe"].strip() and gruppe["liste"], f"{sp}: leere Zutatengruppe"


def test_alle_sprachen_passen_zusammen(rezept):
    de = rezept["de"]
    for sp in SPRACHEN[1:]:
        x = rezept[sp]
        assert len(de["schritte"]) == len(x["schritte"]), sp
        assert len(de["eckdaten"]) == len(x["eckdaten"]), sp
        assert [len(g["liste"]) for g in de["zutaten"]] == [len(g["liste"]) for g in x["zutaten"]], sp


def test_platzhalter_fuer_sterne_texte(rezept):
    for sp in SPRACHEN:
        t = rezept[sp]
        assert "{n}" in t["sterne_label"]
        assert "{d}" in t["schnitt"] and "{n}" in t["schnitt"]


def test_datenschutz_hinweis_hat_alle_teile(rezept):
    """Der kurze Hinweis im Seitenfuß besteht aus drei Teilen: allgemein, Supabase, Web3Forms."""
    for sp in SPRACHEN:
        for feld in ("datenschutz", "datenschutz_db", "datenschutz_formular"):
            assert rezept[sp][feld].strip(), f"{sp}.{feld} fehlt"


def test_website_adresse_ist_https(rezept):
    assert rezept["website_url"].startswith("https://")
    assert rezept["quelle_url"].startswith("https://")


def test_alle_fotos_existieren(rezept):
    dateien = [rezept["foto_fertig"]] + [f["datei"] for f in rezept.get("fotos_schritte", [])]
    for datei in dateien:
        assert (ORDNER / datei).is_file(), datei
    for f in rezept.get("fotos_schritte", []):
        for sp in SPRACHEN:
            assert f[sp].strip(), f"Bildtext fehlt: {f['datei']} ({sp})"
