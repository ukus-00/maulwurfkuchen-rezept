"""Baut die Grundlagen für die Nachbacker-Karte:

- karte-dach.svg     Umriss von Deutschland, Österreich und der Schweiz (mit Nachbarländern blass)
- karte-iberien.svg  Umriss von Spanien und Portugal
- staedte.json     Orte, die man eintragen kann, mit ihrer Position auf der Karte

Die Karte ist eine schlichte, selbst gehostete Grafik. Es gibt keinen Kartendienst
(kein Google Maps, kein OpenStreetMap-Server), also bekommt niemand fremdes die IP-Adresse.

Quellen (einmalig herunterladen, landen nicht im Repository):
  npm pack world-atlas@2.0.2 all-the-cities@3.1.0
  tar xzf world-atlas-2.0.2.tgz      (-> package/countries-50m.json, Natural Earth, gemeinfrei)
  tar xzf all-the-cities-3.1.0.tgz   (-> package/cities.pbf, GeoNames, CC BY 4.0)

Aufruf im Hauptordner:
  python3 werkzeuge/karte_bauen.py PFAD/countries-50m.json PFAD/cities.pbf
"""
import json
import math
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ORDNER = Path(__file__).resolve().parent.parent
BREITE = 1000
MIN_EINWOHNER = 5000         # auf den Karten: kleinere Orte lieber die nächste Stadt wählen
MIN_EINWOHNER_WELT = 500000  # außerhalb der Karten: große Städte und alle Hauptstädte


class Region:
    """Ein Kartenausschnitt: Grenzen (Längen-/Breitengrade), hervorgehobene Länder (ISO-Nummern bei Natural Earth)."""

    def __init__(self, name, west, ost, sued, nord, laender):
        self.name, self.west, self.ost, self.sued, self.nord, self.laender = name, west, ost, sued, nord, laender
        self.kos = math.cos(math.radians((sued + nord) / 2))
        self.mass = BREITE / ((ost - west) * self.kos)
        self.hoehe = round((nord - sued) * self.mass)

    def punkt(self, lon, lat):
        return (lon - self.west) * self.kos * self.mass, (self.nord - lat) * self.mass


# Deutschland, Österreich, Schweiz (und Liechtenstein): Orte heißen einfach "Berlin".
DACH = Region("dach", 5.3, 17.7, 45.5, 55.3, {"276": "DE", "040": "AT", "756": "CH", "438": "LI"})
# Spanien, Portugal, Andorra (ohne Kanaren): Orte heißen "Madrid (ES)", wie in der Weltliste,
# damit frühere Einträge aus der Weltliste jetzt auf dieser Karte erscheinen.
IBERIEN = Region("iberien", -9.9, 4.6, 35.8, 44.0, {"724": "ES", "620": "PT", "020": "AD"})
REGIONEN = [DACH, IBERIEN]

BUNDESLAND = {
    "DE": {"01": "Baden-Württemberg", "02": "Bayern", "03": "Bremen", "04": "Hamburg", "05": "Hessen",
           "06": "Niedersachsen", "07": "Nordrhein-Westfalen", "08": "Rheinland-Pfalz", "09": "Saarland",
           "10": "Schleswig-Holstein", "11": "Brandenburg", "12": "Mecklenburg-Vorpommern", "13": "Sachsen",
           "14": "Sachsen-Anhalt", "15": "Thüringen", "16": "Berlin"},
    "AT": {"01": "Burgenland", "02": "Kärnten", "03": "Niederösterreich", "04": "Oberösterreich", "05": "Salzburg",
           "06": "Steiermark", "07": "Tirol", "08": "Vorarlberg", "09": "Wien"},
}
# GeoNames nennt manche Städte auf Englisch oder Französisch. Hier der deutsche Name.
DEUTSCH = {"Munich": "München", "Vienna": "Wien", "Genève": "Genf", "Cologne": "Köln", "Nuremberg": "Nürnberg",
           "Lucerne": "Luzern", "Neuchâtel": "Neuenburg", "Fribourg": "Freiburg im Üechtland", "Sion": "Sitten",
           "Biel/Bienne": "Biel"}
# Andere Schreibweisen, die beim Eintippen auch gefunden werden sollen (Englisch, Französisch …)
ANDERE = {"München": ["Munich", "Múnich"], "Wien": ["Vienna", "Viena"], "Köln": ["Cologne", "Colonia"], "Nürnberg": ["Nuremberg", "Núremberg"],
          "Genf": ["Geneva", "Genève", "Ginebra"], "Luzern": ["Lucerne", "Lucerna"], "Hannover": ["Hanover", "Hanóver"], "Braunschweig": ["Brunswick"],
          "Biel": ["Bienne"], "Neuenburg": ["Neuchâtel"], "Bern": ["Berna"], "Basel": ["Basilea"], "Frankfurt am Main": ["Fráncfort"],
          "Lisbon (PT)": ["Lissabon", "Lisboa"], "Sevilla (ES)": ["Seville"], "Zaragoza (ES)": ["Saragossa"]}


# ---------- Ländergrenzen aus TopoJSON ----------
def boegen(topo):
    sx, sy = topo["transform"]["scale"]
    tx, ty = topo["transform"]["translate"]
    alle = []
    for bogen in topo["arcs"]:
        x = y = 0
        pkte = []
        for dx, dy in bogen:
            x += dx; y += dy
            pkte.append((x * sx + tx, y * sy + ty))
        alle.append(pkte)
    return alle


def ring(idx, alle):
    pkte = []
    for i in idx:
        b = alle[i] if i >= 0 else alle[~i][::-1]
        pkte.extend(b if not pkte else b[1:])
    return pkte


def zuschneiden(pkte, region, rand=20):
    """Sutherland-Hodgman: schneidet einen Ring auf den Kartenausschnitt (plus Rand) zu."""
    grenzen = [(0, -rand, 1), (0, BREITE + rand, -1), (1, -rand, 1), (1, region.hoehe + rand, -1)]
    for achse, wert, richtung in grenzen:
        if not pkte:
            break
        innen = lambda p: (p[achse] - wert) * richtung >= 0
        neu = []
        for i, p in enumerate(pkte):
            q = pkte[i - 1]
            if innen(p):
                if not innen(q):
                    neu.append(schnitt(q, p, achse, wert))
                neu.append(p)
            elif innen(q):
                neu.append(schnitt(q, p, achse, wert))
        pkte = neu
    return pkte


def schnitt(a, b, achse, wert):
    t = (wert - a[achse]) / (b[achse] - a[achse])
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def pfad(ringe, region):
    teile = []
    for r in ringe:
        p = zuschneiden([region.punkt(*q) for q in r], region)
        gerundet = []
        for x, y in p:
            q = (round(x, 1), round(y, 1))
            if not gerundet or q != gerundet[-1]:
                gerundet.append(q)
        if len(gerundet) < 3:
            continue
        xs = [q[0] for q in gerundet]; ys = [q[1] for q in gerundet]
        if max(xs) - min(xs) < 1.5 and max(ys) - min(ys) < 1.5:
            continue  # winzige Inseln weglassen
        d = f"M{gerundet[0][0]:g} {gerundet[0][1]:g}"
        vx, vy = gerundet[0]
        for x, y in gerundet[1:]:
            d += f"l{round(x - vx, 1):g} {round(y - vy, 1):g}"
            vx, vy = x, y
        teile.append(d + "z")
    return "".join(teile)


def karte(topo, region):
    alle = boegen(topo)
    innen, nachbarn = [], []
    for g in topo["objects"]["countries"]["geometries"]:
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
        ringe = [ring(r, alle) for poly in polys for r in poly]
        d = pfad(ringe, region)
        if d:
            (innen if g.get("id") in region.laender else nachbarn).append(d)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BREITE} {region.hoehe}">'
           f'<!-- Ländergrenzen: Natural Earth (gemeinfrei), erzeugt mit werkzeuge/karte_bauen.py -->'
           f'<path fill="#8c6247" fill-opacity=".07" stroke="#8c6247" stroke-opacity=".25" stroke-width="1.5" stroke-linejoin="round" d="{"".join(nachbarn)}"/>'
           f'<path fill="#8c6247" fill-opacity=".2" stroke="#8c6247" stroke-opacity=".7" stroke-width="2" stroke-linejoin="round" d="{"".join(innen)}"/>'
           "</svg>\n")
    (ORDNER / f"karte-{region.name}.svg").write_text(svg, encoding="utf-8")
    return len(svg)


# ---------- Orte aus GeoNames (all-the-cities, Protocol Buffers) ----------
def orte(pbf_pfad):
    daten = Path(pbf_pfad).read_bytes()
    pos = 0

    def varint():
        nonlocal pos
        n = shift = 0
        while True:
            b = daten[pos]; pos += 1
            n |= (b & 0x7F) << shift
            if b < 0x80:
                return n
            shift += 7

    lon = lat = 0
    while pos < len(daten):
        ende = varint() + pos
        o = {"name": "", "land": "", "region": "", "code": "", "einw": 0}
        while pos < ende:
            schluessel = varint()
            feld, art = schluessel >> 3, schluessel & 7
            if art == 2:
                laenge = varint()
                text = daten[pos:pos + laenge].decode("utf-8"); pos += laenge
                if feld == 2: o["name"] = text
                elif feld == 3: o["land"] = text
                elif feld == 7: o["code"] = text
                elif feld == 8: o["region"] = text
            else:
                n = varint()
                z = (n >> 1) ^ -(n & 1)
                if feld == 9: o["einw"] = n
                elif feld == 10: lon += z
                elif feld == 11: lat += z
        o["lon"], o["lat"] = lon / 1e5, lat / 1e5
        yield o


def einfach(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if unicodedata.category(c) != "Mn")


def staedte(pbf_pfad):
    welt = []
    je_region = {r.name: [] for r in REGIONEN}
    for o in orte(pbf_pfad):
        if o["code"] in ("PPLX", "PPLH", "PPLQ", "PPLW"):
            continue  # Stadtteile und verlassene Orte
        region = next((r for r in REGIONEN if o["land"] in r.laender.values()), None)
        if region and o["einw"] >= MIN_EINWOHNER:
            if region is DACH:
                o["name"] = DEUTSCH.get(o["name"], o["name"])
            je_region[region.name].append(o)
        elif o["einw"] >= MIN_EINWOHNER_WELT or o["code"] == "PPLC":
            welt.append(o)

    karten, auf_karte = {}, set()
    for region in REGIONEN:
        eintraege = (dach_namen if region is DACH else iberien_namen)(je_region[region.name], region, welt)
        sortiert = sorted(eintraege.items(), key=lambda kv: -kv[1][2])  # große Orte zuerst
        karten[region.name] = [[n, w[0], w[1]] for n, w in sortiert]
        auf_karte |= set(eintraege)

    weitere = {}
    for o in sorted(welt, key=lambda o: -o["einw"]):
        name = f'{o["name"]} ({o["land"]})'
        if name not in weitere and name not in auf_karte:
            weitere[name] = o["einw"]

    ergebnis = {
        "hinweis": "Erzeugt mit werkzeuge/karte_bauen.py. Orte: GeoNames (CC BY 4.0, geonames.org), auf den Karten ab "
                   f"{MIN_EINWOHNER} Einwohnern, weltweit ab {MIN_EINWOHNER_WELT} und alle Hauptstädte.",
        "karten": karten,
        "welt": [n for n, _ in sorted(weitere.items(), key=lambda kv: -kv[1])],
        "andere": {alt: name for name, alts in ANDERE.items() if any(name == o[0] for k in karten.values() for o in k) for alt in alts},
    }
    text = json.dumps(ergebnis, ensure_ascii=False, separators=(",", ":"))
    (ORDNER / "staedte.json").write_text(text + "\n", encoding="utf-8")
    return {k: len(v) for k, v in karten.items()}, len(ergebnis["welt"]), len(text)


def position(o, region):
    """Position auf der Karte in Prozent, oder None, wenn der Ort außerhalb liegt."""
    x, y = region.punkt(o["lon"], o["lat"])
    if not (0 <= x <= BREITE and 0 <= y <= region.hoehe):
        return None
    return [round(x / BREITE * 100, 2), round(y / region.hoehe * 100, 2), o["einw"]]


def dach_namen(liste, region, welt):
    """Gleiche Namen unterscheiden: "Neustadt (Bayern)". Bleibt es doppelt, gewinnt der größere Ort."""
    nach_name = defaultdict(list)
    for o in liste:
        nach_name[einfach(o["name"])].append(o)
    eintraege = {}
    for gruppe in nach_name.values():
        gruppe.sort(key=lambda o: -o["einw"])
        # Ist ein Ort viel größer als alle gleichnamigen (Essen, Münster …), behält er den einfachen Namen.
        klar = len(gruppe) == 1 or gruppe[0]["einw"] >= 3 * gruppe[1]["einw"]
        for i, o in enumerate(gruppe):
            name = o["name"]
            if not (klar and i == 0):
                zusatz = BUNDESLAND.get(o["land"], {}).get(o["region"]) or o["region"] or o["land"]
                name = f"{name} ({zusatz})" if o["land"] == "DE" else f"{name} ({zusatz}, {o['land']})"
            if einfach(name) in {einfach(k) for k in eintraege}:
                continue
            pos = position(o, region)
            if pos:
                eintraege[name] = pos
    return eintraege


def iberien_namen(liste, region, welt):
    """Spanien und Portugal: "Valencia (ES)". Gleichnamige kleinere Orte fallen weg.
    Orte außerhalb des Ausschnitts (Kanaren, Madeira, Azoren) kommen in die Weltliste."""
    eintraege = {}
    for o in sorted(liste, key=lambda o: -o["einw"]):
        name = f'{o["name"]} ({o["land"]})'
        if name in eintraege:
            continue
        pos = position(o, region)
        if pos:
            eintraege[name] = pos
        else:
            welt.append(o)  # Kanaren, Madeira, Azoren: in der Liste "Außerhalb der Karte"
    return eintraege


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    topo = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for region in REGIONEN:
        print(f"karte-{region.name}.svg:", karte(topo, region), "Bytes")
    print("staedte.json: Orte auf den Karten %s, %d weitere, %d Bytes" % staedte(sys.argv[2]))
