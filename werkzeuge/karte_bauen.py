"""Baut die Grundlagen für die Nachbacker-Karte:

- karte-dach.svg   Umriss von Deutschland, Österreich und der Schweiz (mit Nachbarländern blass)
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

# Ausschnitt der Karte (Längen- und Breitengrade)
WEST, OST, SUED, NORD = 5.3, 17.7, 45.5, 55.3
BREITE = 1000
KOS = math.cos(math.radians((SUED + NORD) / 2))
MASS = BREITE / ((OST - WEST) * KOS)
HOEHE = round((NORD - SUED) * MASS)

DACH = {"276": "DE", "040": "AT", "756": "CH", "438": "LI"}
MIN_EINWOHNER_DACH = 5000   # kleinere Orte: lieber die nächste Stadt wählen
MIN_EINWOHNER_WELT = 500000  # außerhalb von D-A-CH: große Städte und alle Hauptstädte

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
ANDERE = {"München": ["Munich"], "Wien": ["Vienna"], "Köln": ["Cologne"], "Nürnberg": ["Nuremberg"],
          "Genf": ["Geneva", "Genève"], "Luzern": ["Lucerne"], "Hannover": ["Hanover"], "Braunschweig": ["Brunswick"],
          "Biel": ["Bienne"], "Neuenburg": ["Neuchâtel"]}


def punkt(lon, lat):
    return (lon - WEST) * KOS * MASS, (NORD - lat) * MASS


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


def zuschneiden(pkte, rand=20):
    """Sutherland-Hodgman: schneidet einen Ring auf den Kartenausschnitt (plus Rand) zu."""
    grenzen = [(0, -rand, 1), (0, BREITE + rand, -1), (1, -rand, 1), (1, HOEHE + rand, -1)]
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


def pfad(ringe):
    teile = []
    for r in ringe:
        p = zuschneiden([punkt(*q) for q in r])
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


def karte(topo_pfad):
    topo = json.loads(Path(topo_pfad).read_text(encoding="utf-8"))
    alle = boegen(topo)
    dach, nachbarn = [], []
    for g in topo["objects"]["countries"]["geometries"]:
        polys = g["arcs"] if g["type"] == "MultiPolygon" else [g["arcs"]] if g["type"] == "Polygon" else []
        ringe = [ring(r, alle) for poly in polys for r in poly]
        d = pfad(ringe)
        if d:
            (dach if g.get("id") in DACH else nachbarn).append(d)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {BREITE} {HOEHE}">'
           f'<!-- Ländergrenzen: Natural Earth (gemeinfrei), erzeugt mit werkzeuge/karte_bauen.py -->'
           f'<path fill="#8c6247" fill-opacity=".07" stroke="#8c6247" stroke-opacity=".25" stroke-width="1.5" stroke-linejoin="round" d="{"".join(nachbarn)}"/>'
           f'<path fill="#8c6247" fill-opacity=".2" stroke="#8c6247" stroke-opacity=".7" stroke-width="2" stroke-linejoin="round" d="{"".join(dach)}"/>'
           "</svg>\n")
    (ORDNER / "karte-dach.svg").write_text(svg, encoding="utf-8")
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
    dach, welt = [], []
    for o in orte(pbf_pfad):
        if o["code"] in ("PPLX", "PPLH", "PPLQ", "PPLW"):
            continue  # Stadtteile und verlassene Orte
        if o["land"] in DACH.values():
            if o["einw"] >= MIN_EINWOHNER_DACH:
                o["name"] = DEUTSCH.get(o["name"], o["name"])
                dach.append(o)
        elif o["einw"] >= MIN_EINWOHNER_WELT or o["code"] == "PPLC":
            welt.append(o)

    # Gleiche Namen unterscheiden: "Neustadt (Bayern)". Bleibt es doppelt, gewinnt der größere Ort.
    nach_name = defaultdict(list)
    for o in dach:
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
            x, y = punkt(o["lon"], o["lat"])
            if not (0 <= x <= BREITE and 0 <= y <= HOEHE):
                continue
            eintraege[name] = [round(x / BREITE * 100, 2), round(y / HOEHE * 100, 2), o["einw"]]

    weitere = {}
    for o in sorted(welt, key=lambda o: -o["einw"]):
        name = f'{o["name"]} ({o["land"]})'
        if name not in weitere:
            weitere[name] = o["einw"]

    # Größere Orte zuerst, damit beim Tippen Berlin vor Berlingerode kommt.
    sortiert = sorted(eintraege.items(), key=lambda kv: -kv[1][2])
    ergebnis = {
        "hinweis": "Erzeugt mit werkzeuge/karte_bauen.py. Orte: GeoNames (CC BY 4.0, geonames.org), ab "
                   f"{MIN_EINWOHNER_DACH} Einwohnern in D-A-CH, weltweit ab {MIN_EINWOHNER_WELT} und alle Hauptstädte.",
        "karte": [[n, w[0], w[1]] for n, w in sortiert],
        "welt": [n for n, _ in sorted(weitere.items(), key=lambda kv: -kv[1])],
        "andere": {alt: name for name, alts in ANDERE.items() if name in eintraege for alt in alts},
    }
    text = json.dumps(ergebnis, ensure_ascii=False, separators=(",", ":"))
    (ORDNER / "staedte.json").write_text(text + "\n", encoding="utf-8")
    return len(ergebnis["karte"]), len(ergebnis["welt"]), len(text)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    print("karte-dach.svg:", karte(sys.argv[1]), "Bytes")
    print("staedte.json: %d Orte auf der Karte, %d weitere, %d Bytes" % staedte(sys.argv[2]))
