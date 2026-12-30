"""Startseite: Hinweis zur Verwendung, kurze Anleitung und Übersicht der Seiten."""
import streamlit as st

from ui import design

# je Seite (url_path aus main.py): Symbol und Beschreibung
INHALT = {
    "rechner": ("rechner", "Wetterdaten sowie stündliche Erträge von Photovoltaik, Solarthermie und Windkraft."),
    "lastprofile": ("lastprofile", "Stündlicher Bedarf an Strom, Wärme und Kälte: aus Standardlastprofilen oder für "
                                   "einzelne Gebäude mit Nutzerverhalten."),
    "heizkurve": ("wetter", "Vor- und Rücklauftemperatur je nach Außentemperatur und Heizfläche, auch als "
                            "Stundenprofil."),
    "waermeuebertrager": ("waermeuebertrager", "Fläche oder Austrittstemperaturen berechnen und Bauarten vergleichen."),
    "stoffdaten": ("wetter", "Stoffwerte, Gemische und Zustandsdiagramme, dazu Prozesse wie Wärmepumpe und "
                             "Dampfkraft."),
    "leistungskurven": ("windpark", "Leistungskurven von bis zu drei Windenergieanlagen vergleichen."),
    "koordinator": ("koordinator", "Längen- und Breitengrade zu einer Adressliste aus Excel, zum Beispiel für QGIS."),
}

HINWEIS = """
**Diese Tools sind Hilfestellungen für eine erste Einschätzung.**

- Nicht alle Methoden sind validiert. Viele Vorgaben sind Richtwerte und passen nicht zu jedem Projekt.
- Für eine genauere Planung die Werte immer prüfen, kritisch hinterfragen und mit anderen Tools nachrechnen.
- Die Ergebnisse ersetzen keine Fachplanung, keine Auslegung und keinen Nachweis nach Norm.
"""

ANLEITUNG = """
1. **Ort und Jahr:** Links in der Seitenleiste eine Stadt und ein Wetterjahr wählen. Nötig für alles, was mit Wetterdaten rechnet.
2. **Seite wählen:** Links in der Navigation oder unten in der Übersicht.
3. **Werte eingeben:** Richtwerte sind oft vorbelegt. Bekannte Projektwerte immer selbst eintragen.
4. **Ergebnis prüfen:** Passt die Größenordnung, zum Beispiel zu Kennwerten oder einem ähnlichen Projekt?
5. **Weiterverwenden:** Viele Ergebnisse lassen sich als Excel-Datei herunterladen.
"""

WISSENSWERTES = """
- **Eingaben** bleiben beim Seitenwechsel erhalten, gehen beim Neuladen im Browser aber verloren.
- **Zeitangaben:** Wetter und Erträge laufen in UTC, also eine Stunde (im Sommer zwei) hinter der deutschen Uhrzeit.
- **Auflösung:** Zeitreihen sind Stundenwerte. Kürzere Spitzen sind darin nicht zu sehen.
- **Quellen:** Wetter von [Open-Meteo](https://open-meteo.com/), Leistungskurven von [renewables.ninja](https://www.renewables.ninja/), Stoffdaten von [CoolProp](http://www.coolprop.org/)
"""


def app(seiten):
    """seiten: alle Seiten der Navigation außer dieser"""
    design.seitenkopf("MB Tools", "Erste Hilfestellung für Energieingenieure: in Sekunden eine Größenordnung und "
                      "Stundenprofile für eigene Berechnungen.", "rechner")
    with st.container(key="haftungshinweis"):
        st.warning(HINWEIS, icon=":material/warning:")

    links, rechts = st.columns(2)
    with links, design.karte("start_anleitung"):
        st.subheader("So geht es")
        st.markdown(ANLEITUNG)
    with rechts, design.karte("start_wissen"):
        st.subheader("Gut zu wissen")
        st.markdown(WISSENSWERTES)

    st.subheader("Übersicht")
    for i in range(0, len(seiten), 3):
        for spalte, seite in zip(st.columns(3), seiten[i:i + 3]):
            symbol, text = INHALT[seite.url_path]
            with spalte, design.karte(f"seite_{seite.url_path}"):
                st.markdown(f'<img src="app/static/symbole/{symbol}.png" alt="" height="56">', unsafe_allow_html=True)
                st.page_link(seite, label=f"**{seite.title}**", icon=":material/arrow_forward:")
                st.caption(text)
