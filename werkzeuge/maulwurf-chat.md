# Rezept-Chatbot „Maulwurf“ / „Mole“

Unten rechts auf der Website steht **Frag den Maulwurf** (englisch: **Ask Mole**). Der Maulwurf ist
**keine KI**: Er läuft komplett im Browser des Gastes, kostet nichts und schickt keine Fragen ins Internet.
GoatCounter zählt nur, **wie oft** gefragt wurde (`chat-frage-de` / `chat-frage-en`) und wie oft er
keine Antwort wusste (`chat-unbeantwortet-de` / `-en`), nie den Text der Frage.

## Was er kann

- **Mengenfragen** („Wie viel Zucker?“, „How many eggs?“): sucht die Zutat in `rezept.json` und nennt die Menge.
- **Umrechnen** („Mengen für eine 20-cm-Form?“, „18er Form“, „9 inch pan“, „halbe Menge“, „doppelte Menge“):
  rechnet alle Zutaten (oder nur die gefragte) um und rundet sinnvoll.
- **Feste Fragen und Antworten** aus `faq.json`: andere Wörter für Zutaten (Sahnesteif, Schlagobers, EL/TL …),
  Ersatz, Temperatur, Kühlen, Aushöhlen, Allergene, Haltbarkeit, Cups usw.

## Fragen und Antworten ändern

In `faq.json` steht jeder Eintrag einmal auf Deutsch und einmal auf Englisch:

```json
{
  "id": "vanille",
  "de": { "frage": "Was ist Vanillezucker?", "stichworte": ["vanille", "vanillin"], "antwort": "..." },
  "en": { "frage": "What is vanilla sugar?",  "stichworte": ["vanilla"],            "antwort": "..." }
}
```

- **stichworte**: klein geschrieben. Kommt eines davon in der Frage vor, passt der Eintrag. Umlaute
  sind egal (`kühl` passt auch auf „kuehl“). Ein Leerzeichen am Ende (`"el "`) heißt: nur als ganzes Wort.
- Passen mehrere Einträge, gewinnt der mit den längsten passenden Stichworten.
- Neue Zeile in der Antwort: `\n`.

Danach `python3 werkzeuge/bauen.py` ausführen, damit die Änderungen in `index.html` landen.

Tipp: Steigt im GoatCounter-Dashboard `chat-unbeantwortet` stark an, fehlen Fragen in `faq.json`.

## Chat ausblenden

In `werkzeuge/bauen.py` die Zeile `{chat}` (unten in der Funktion `block`) löschen und neu bauen.
