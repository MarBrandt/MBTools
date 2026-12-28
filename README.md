# MB Tools

Start:

    .venv\Scripts\python.exe -m streamlit run main.py

Vorher `.streamlit/secrets.toml` anlegen und den OpenCage-Schlüssel eintragen:

    opencage_api_key = "..."

- `core/` Berechnungen und Wetterabruf
- `views/` eine Datei je Seite
- `ui/common.py` Ortswahl, Karte, Zwischenspeicher, Ergebnisse
- `ui/design.py` Farben, Karten, Kennzahlen, Diagramme
- `static/` Schrift Nunito Sans (freie Lizenz, siehe OFL.txt) und Symbole
- `.streamlit/config.toml` Farben und Schrift der Oberfläche
- `data/` feste Tabellen
