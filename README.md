# MB Tools

Web-App für Energieingenieure: liefert in Sekunden belastbare Größenordnungen und Stundenprofile für eigene Berechnungen. Eine genaue Planung ersetzt sie nicht: Nicht alle Methoden sind validiert, Werte deshalb prüfen und mit anderen Tools nachrechnen.

| Seite | Inhalt |
|---|---|
| Start | Hinweis zur Verwendung, kurze Anleitung und Übersicht |
| Erneuerbare Energien | Wetterdaten sowie Erträge von Photovoltaik, Solarthermie und Windkraft für einen Ort und ein Jahr |
| Lastprofile | Stündlicher Bedarf an Strom, Wärme und Kälte aus Standardlastprofilen oder für einzelne Gebäude mit Nutzerverhalten |
| Heizkurve | Vor- und Rücklauftemperatur je nach Außentemperatur und Heizfläche, auch als Stundenprofil |
| Wärmeübertrager | Auslegung, Nachrechnung und Temperaturverlauf verschiedener Bauarten |
| Stoffdaten und Kreisprozesse | Stoffwerte, Gemische und Zustandsdiagramme, dazu Prozesse wie Wärmepumpe und Dampfkraft |
| Leistungskurven | Vergleich von Windenergieanlagen |
| Koordinator | Koordinaten zu einer Adressliste aus Excel, zum Beispiel für QGIS |

Viele Ergebnisse lassen sich als Excel-Datei herunterladen.

## Start (Windows)

    .venv\Scripts\python.exe -m pip install -r requirements.txt
    .venv\Scripts\python.exe -m streamlit run main.py

Für die Ortssuche vorher `.streamlit/secrets.toml` anlegen und den OpenCage-Schlüssel eintragen:

    opencage_api_key = "..."

## Aufbau

- `main.py` Start und Navigation
- `views/` Seiten
- `core/` Berechnungen, Stoffdaten, Wetterabruf und Excel-Export
- `ui/` Gestaltung und gemeinsame Bausteine
- `data/` feste Tabellen
- `static/` Schrift Nunito Sans (freie Lizenz, siehe `static/fonts/OFL.txt`) und Symbole
- `.streamlit/config.toml` Farben und Schrift der Oberfläche

Wetterdaten: [Open-Meteo](https://open-meteo.com/), Leistungskurven: [renewables.ninja](https://www.renewables.ninja/), Stoffdaten: [CoolProp](http://www.coolprop.org/)
