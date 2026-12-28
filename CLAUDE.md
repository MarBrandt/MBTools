# MB Tools

Streamlit-App als erste Hilfestellung für Energieingenieure: in Sekunden eine belastbare Größenordnung und Stundenprofile, die in eigenen Berechnungen weiterverwendet werden. Genaue Planung machen andere Werkzeuge.

## Zusammenarbeit
- Antworte auf Deutsch, knapp und verständlich. Ich bin Ingenieur, kein Softwareentwickler.
- Stelle bei neuen Funktionen zuerst die wichtigsten Fragen und zeige einen kurzen Plan. Erst danach programmieren.
- Token sparen: keine große Testsuite. Kurzer Startcheck aller Seiten und Vergleich einzelner Werte mit einer verlässlichen Quelle genügen.
- Nicht committen und nicht pushen. Das mache ich selbst.
- `.streamlit/secrets.toml` nicht öffnen, ausgeben oder ändern.
- Bestehende Berechnungen nur ändern, wenn ich es ausdrücklich möchte.

## Start (Windows)
    .venv\Scripts\python.exe -m streamlit run main.py

Pakete: `.venv\Scripts\python.exe -m pip install -r requirements.txt`. Neue Pakete mit fester Version in `requirements.txt` eintragen, denn die App läuft auch auf Streamlit Community Cloud.

## Aufbau
- `main.py`: Start, Navigation (`st.Page`), Ortswahl in der Seitenleiste
- `views/`: eine Datei je Seite mit der Funktion `app()`
- `core/`: Berechnungen, Wetterabruf und Excel-Export, ohne Oberfläche
- `ui/design.py`: Farben, Karten, Kennzahlen, Diagramme
- `ui/common.py`: Ort, Wetter, Ergebnisse merken, Download
- `ui/wetterbilder.py`: Auswahl und Diagramme der Wetterdaten
- `static/`: Schrift Nunito Sans und Symbole (PNG, denn SVG liefert Streamlit aus diesem Ordner nicht als Bild aus)
- `data/`: feste Tabellen

## Bausteine für neue Seiten
- `design.seitenkopf(titel, text, symbol)`, `design.karte(name)`, `design.kennzahlen((Name, Wert, Einheit), ...)`
- `design.eingabe(key, vorgabe)` als `key` jedes Eingabefelds, sonst gehen Eingaben beim Seitenwechsel verloren. Dann kein `value=` angeben.
- `design.umschalter(...)` für Schaltflächen, `design.zahl(...)` für deutsche Zahlen
- `design.diagrammkarte(titel, ansichten, key)` für Plotly-Diagramme mit Umschalter
- `common.download(label, df, dateiname, key)` für Excel
- Seiten ohne Ortsbezug rufen `common.ort_oder_hinweis()` nicht auf

## Gestaltung (GP JOULE)
- Gelb `#FFE520` nur für die aktive Seite und die Hauptaktion, darauf immer schwarze Schrift
- Strom `#FFE524`, Wärme `#990800`, Wasserstoff und Wasser `#0088CC`, Orange `#EA5408`, Grau `#555759`
- Überschriften in Versalien, Einheiten nie (kWh, nicht KWH)
- Weiße Karten auf hellgrauem Grund, nur interaktive Plotly-Diagramme

## Bekannte Stolperstellen
- Wetter und Erträge laufen in UTC, die BDEW-Stromprofile in deutscher Ortszeit
- BDEW-Feiertage sind nur für 2019 hinterlegt und teils falsch
