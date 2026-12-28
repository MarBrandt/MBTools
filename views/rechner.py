"""Wetterdaten und Erträge von Photovoltaik, Solarthermie und Windkraft."""
import numpy as np
import pandas as pd
import streamlit as st

from core import calculations
from ui import common, design

# Spaltennamen im Excel-Download der Wetterdaten
EXPORT_NAMES = {
    "temperature_2m": "Umgebungstemperatur in °C",
    "diffuse_radiation": "Diffusstrahlung in W/m²",
    "direct_radiation": "Direktstrahlung in W/m²",
    "wind_speed_10m": "Windgeschwindigkeit in m/s",
    "relative_humidity_2m": "Relative Luftfeuchte in %",
    "dew_point_2m": "Taupunkt in °C",
    "surface_pressure": "Luftdruck am Boden in hPa",
    "pressure_msl": "Luftdruck auf Meereshöhe in hPa",
    "global_tilted_irradiance": "Globalstrahlung horizontal (GTI 0°) in W/m²",
    "shortwave_radiation": "Globalstrahlung horizontal in W/m²",
    "direct_normal_irradiance": "Direktnormalstrahlung in W/m²",
    "wind_speed_100m": "Windgeschwindigkeit 100 m in m/s",
    "wind_direction_10m": "Windrichtung 10 m in °",
    "wind_direction_100m": "Windrichtung 100 m in °",
    "wind_gusts_10m": "Windböen 10 m in m/s",
    "precipitation": "Niederschlag in mm",
    "rain": "Regen in mm",
    "snowfall": "Neuschnee in cm",
    "snow_depth": "Schneehöhe in m",
    "cloud_cover": "Bewölkung gesamt in %",
    "cloud_cover_low": "Bewölkung tief in %",
    "cloud_cover_mid": "Bewölkung mittel in %",
    "cloud_cover_high": "Bewölkung hoch in %",
    "soil_temperature_0_to_7cm": "Bodentemperatur 0–7 cm in °C",
    "soil_moisture_0_to_7cm": "Bodenfeuchte 0–7 cm in m³/m³",
    "soil_temperature_7_to_28cm": "Bodentemperatur 7–28 cm in °C",
    "soil_moisture_7_to_28cm": "Bodenfeuchte 7–28 cm in m³/m³",
    "soil_temperature_28_to_100cm": "Bodentemperatur 28–100 cm in °C",
    "soil_moisture_28_to_100cm": "Bodenfeuchte 28–100 cm in m³/m³",
    "soil_temperature_100_to_255cm": "Bodentemperatur 100–255 cm in °C",
    "soil_moisture_100_to_255cm": "Bodenfeuchte 100–255 cm in m³/m³",
}

# Kennwerte der Kollektoren: eta_k0, a1, a2
KOLLEKTOREN = {"Flachkollektor": (0.773, 2.27, 0.018),
               "Vakuumröhrenkollektor": (0.687, 0.613, 0.003)}

feed_flow_data = pd.read_json("data/Vorlauftemperaturdaten")
turbine_model = pd.read_json("data/Windkraftanlagen")
power_curves = common.load_power_curves()
# nur Turbinen anbieten, für die eine Leistungskurve vorliegt
turbines = [name for name in turbine_model[0] if name.replace(" ", ".") in power_curves.columns]


def vorlauf(kennlinie, umgebungstemperatur):
    daten = feed_flow_data[kennlinie]
    return pd.Series(calculations.vorlauftemperatur(x=daten['Umgebungstemperaturkennlinie'],
                                                    y=daten['Vorlauftemperaturkennlinie'],
                                                    umgebungstemperatur=umgebungstemperatur),
                     index=umgebungstemperatur.index)


def ausrichtung(name):
    neigung = st.slider("Neigung in °", min_value=0, max_value=90, key=design.eingabe(f"neigung_{name}", 25))
    azimut = st.slider("Ausrichtung in °", min_value=0, max_value=359, key=design.eingabe(f"azimut_{name}", 180),
                       help="0° Norden, 90° Osten, 180° Süden, 270° Westen")
    return neigung, azimut


def temperaturen(reihe):
    design.kennzahlen(("Höchste Temperatur", reihe.max(), "°C"),
                      ("Niedrigste Temperatur", reihe.min(), "°C"),
                      ("Mittlere Temperatur", reihe.mean(), "°C"))


def ertrag(name, leistung, nennleistung):
    summe = leistung.sum()
    design.kennzahlen(("Höchste Leistung", leistung.max(), "kW"),
                      (name, summe / 1000, "MWh"),
                      ("Vollbenutzungsstunden", summe / nennleistung if nennleistung else np.nan, "h"))


# %% Reiter

def wetter(ort):
    links, rechts = st.columns([2, 5])
    with links, design.karte("wetter"):
        st.subheader("Standort")
        common.show_map(ort)
        knopf = "Wetterdaten laden"
        if st.button(knopf, type="primary", width="stretch"):
            weather = common.wetter_laden(ort, tilt=0, azimuth=180)
            if weather is not None:
                export = weather.rename(columns=EXPORT_NAMES)[list(EXPORT_NAMES.values())]
                export.insert(0, "Datum", export.index)
                common.ergebnis_speichern("wetter", ort, None, tabelle=export, temperatur=weather["temperature_2m"])

    with rechts:
        ergebnis = common.ergebnis_oder_hinweis("wetter", None, knopf)
        if ergebnis is None:
            return
        temperaturen(ergebnis["temperatur"])
        design.jahresdiagramm(ergebnis["temperatur"], "Umgebungstemperatur", "°C", design.ORANGE, key="wetter")
        alt = ergebnis["ort"]
        common.download("Wetterdaten herunterladen", ergebnis["tabelle"],
                        f"Umgebungsdaten_{alt.stadt}_{alt.jahr}.xlsx", key="dl_wetter")


def photovoltaik(ort):
    links, rechts = st.columns([2, 5])
    with links, design.karte("pv"):
        st.subheader("Anlage")
        art = st.radio("Berechnung nach", options=["Peakleistung", "Fläche"], horizontal=True,
                       key=design.eingabe("pv_art", "Peakleistung"))
        if art == "Fläche":
            flaeche = st.number_input("Verfügbare Fläche in m²", min_value=0, step=100, key=design.eingabe("pv_flaeche", 1))
            nutzung = st.slider("Flächennutzungsgrad in %", min_value=0, max_value=100, step=10,
                                key=design.eingabe("pv_nutzung", 100)) / 100
            eta = st.number_input("Modulwirkungsgrad in %", min_value=0, max_value=100, step=1,
                                  key=design.eingabe("pv_eta", 17)) / 100
            groesse = (flaeche, nutzung, eta)
        else:
            groesse = st.number_input("Installierte Leistung in kWp", min_value=0, step=100,
                                      key=design.eingabe("pv_leistung", 1))
        neigung, azimut = ausrichtung("pv")
        eingaben = (art, groesse, neigung, azimut)

        knopf = "Photovoltaik berechnen"
        if st.button(knopf, type="primary", width="stretch"):
            weather = common.wetter_laden(ort, tilt=neigung, azimuth=azimut)
            if weather is not None:
                irradiance = weather["global_tilted_irradiance"] / 1000      # kW/m²
                if art == "Fläche":
                    module_area = flaeche * nutzung
                    nennleistung = module_area * eta   # kWp
                    pv = calculations.pv_power(irradiance, eta_pv=eta) * module_area
                else:
                    nennleistung = groesse
                    pv = irradiance * nennleistung * (1 - 0.16)
                common.ergebnis_speichern("pv", ort, eingaben, leistung=pv, nennleistung=nennleistung)

    with rechts:
        ergebnis = common.ergebnis_oder_hinweis("pv", eingaben, knopf)
        if ergebnis is None:
            return
        ertrag("Stromertrag", ergebnis["leistung"], ergebnis["nennleistung"])
        design.jahresdiagramm(ergebnis["leistung"], "Leistung Photovoltaik", "kW", design.STROM, key="pv")
        alt = ergebnis["ort"]
        common.download("PV-Ertrag herunterladen", pd.DataFrame({"Photovoltaik [kW]": ergebnis["leistung"]}),
                        f"PV_Ertrag_{alt.stadt}_{alt.jahr}.xlsx", key="dl_pv")


def solarthermie(ort):
    links, rechts = st.columns([2, 5])
    with links, design.karte("st"):
        st.subheader("Anlage")
        typ = st.selectbox("Kollektortyp", options=list(KOLLEKTOREN), key=design.eingabe("st_typ", "Flachkollektor"))
        flaeche = st.number_input("Verfügbare Fläche in m²", min_value=0, step=100, key=design.eingabe("st_flaeche", 1))
        nutzung = st.slider("Flächennutzungsgrad in %", min_value=0, max_value=100, step=10,
                            key=design.eingabe("st_nutzung", 100)) / 100
        neigung, azimut = ausrichtung("st")

        st.subheader("Temperaturen")
        kennlinie = st.selectbox("Temperaturkennlinie des Netzes", options=list(feed_flow_data.columns),
                                 key=design.eingabe("kennlinie", feed_flow_data.columns[0]))
        niveau = st.radio("Einspeisung mit", options=["Vorlauftemperatur", "Feste Temperatur"], horizontal=True,
                          key=design.eingabe("st_niveau", "Vorlauftemperatur"),
                          help="Die Austrittstemperatur der Kollektoren bestimmt, wie effizient die Anlage arbeitet.")
        if niveau == "Feste Temperatur":
            austritt = st.number_input("Austrittstemperatur in °C", key=design.eingabe("st_austritt", 60))
            eintritt = st.number_input("Eintrittstemperatur in °C", key=design.eingabe("st_eintritt", 30))
            temperatur = (austritt, eintritt)
        else:
            temperatur = kennlinie
        eingaben = (typ, flaeche, nutzung, neigung, azimut, temperatur)

        knopf = "Solarthermie berechnen"
        if st.button(knopf, type="primary", width="stretch"):
            weather = common.wetter_laden(ort, tilt=neigung, azimuth=azimut)
            if weather is not None:
                if niveau == "Vorlauftemperatur":
                    austritt = vorlauf(kennlinie, weather["temperature_2m"])
                    eintritt = feed_flow_data[kennlinie]['Rücklauftemperatur'][0]
                eta_k0, a1, a2 = KOLLEKTOREN[typ]
                leistung = calculations.st_power(umgebungstemperatur=weather["temperature_2m"],
                                                 vorlauftemperatur=austritt, ruecklauftemperatur=eintritt,
                                                 irradiance=weather["global_tilted_irradiance"] / 1000,
                                                 eta_k0=eta_k0, a1=a1, a2=a2) * flaeche * nutzung
                common.ergebnis_speichern("st", ort, eingaben,
                                          leistung=pd.Series(leistung, index=weather.index))

    with rechts:
        ergebnis = common.ergebnis_oder_hinweis("st", eingaben, knopf)
        if ergebnis is not None:
            ertrag("Wärmeertrag", ergebnis["leistung"], ergebnis["leistung"].max())
            design.jahresdiagramm(ergebnis["leistung"], "Leistung Solarthermie", "kW", design.WAERME, key="st")
            alt = ergebnis["ort"]
            common.download("Solarthermie-Ertrag herunterladen",
                            pd.DataFrame({"Solarthermie [kW]": ergebnis["leistung"]}),
                            f"ST_Ertrag_{alt.stadt}_{alt.jahr}.xlsx", key="dl_st")

        # Die Vorlauftemperatur braucht nur die Wetterdaten, nicht die Solarthermie
        if common.ist_aktuell("wetter", ort):
            st.subheader("Vorlauftemperatur im Netz")
            reihe = vorlauf(kennlinie, common.ergebnis("wetter")["temperatur"])
            temperaturen(reihe)
            design.jahresdiagramm(reihe, "Vorlauftemperatur", "°C", design.WAERME, key="vorlauf")
            common.download("Vorlauftemperatur herunterladen", pd.DataFrame({"Vorlauftemperatur": reihe}),
                            f"Vorlauftemperatur_{ort.stadt}_{ort.jahr}.xlsx", key="dl_vorlauf")
    return kennlinie


def windkraft(ort):
    links, rechts = st.columns([2, 5])
    with links, design.karte("wind"):
        st.subheader("Anlage")
        typ = st.selectbox("Turbinentyp", options=turbines, key=design.eingabe("wind_typ", turbines[0]))
        hoehe = st.number_input("Nabenhöhe in m", step=5, min_value=10, max_value=300,
                                key=design.eingabe("wind_hoehe", 100))
        nennleistung = st.number_input("Nennleistung in kW", min_value=0, step=100, key=design.eingabe("wind_leistung", 2000))
        eingaben = (typ, hoehe, nennleistung)

        knopf = "Windkraft berechnen"
        if st.button(knopf, type="primary", width="stretch"):
            weather = common.wetter_laden(ort, tilt=0, azimuth=180)
            if weather is not None:
                power, hub_speed = calculations.wind_power(weather, hub_height=hoehe,
                                                           power_curve=power_curves[typ.replace(" ", ".")],
                                                           speed_steps=power_curves["speed"],
                                                           nominal_power=nennleistung)
                common.ergebnis_speichern("wind", ort, eingaben, nennleistung=nennleistung, tabelle=pd.DataFrame({
                    "Datum": weather.index,
                    "el. Leistung in kW": power,
                    "Windgeschwindigkeit in m/s": hub_speed}, index=weather.index))

    with rechts:
        ergebnis = common.ergebnis_oder_hinweis("wind", eingaben, knopf)
        if ergebnis is None:
            return
        leistung = ergebnis["tabelle"]["el. Leistung in kW"]
        ertrag("Stromertrag", leistung, ergebnis["nennleistung"])
        design.jahresdiagramm(leistung, "Leistung Windkraft", "kW", design.STROM, key="wind")
        alt = ergebnis["ort"]
        common.download("Wind-Ertrag herunterladen", ergebnis["tabelle"],
                        f"Ertrag Windkraft_{alt.stadt}_{alt.jahr}.xlsx", key="dl_wind")


def gesamtdownload(ort, kennlinie):
    teile = {"wetter": "Wetter", "pv": "Photovoltaik", "st": "Solarthermie", "wind": "Windkraft"}
    fertig = {name: common.ist_aktuell(name, ort) for name in teile}
    with design.karte("gesamt"):
        st.subheader(f"Ergebnisse für {ort.stadt} {ort.jahr}")
        for name, titel in teile.items():
            st.markdown(f":material/check_circle: {titel}" if fertig[name]
                        else f":material/radio_button_unchecked: {titel}: noch nicht berechnet")

        if fertig["pv"] and fertig["st"]:
            pv, waerme = common.ergebnis("pv")["leistung"], common.ergebnis("st")["leistung"]
            common.download("PV und Solarthermie herunterladen",
                            pd.DataFrame({"Photovoltaik [kW]": pv, "Solarthermie [kW]": waerme}),
                            f"PV_ST_Ertrag_{ort.stadt}_{ort.jahr}.xlsx", key="dl_pv_st")
        if not all(fertig.values()):
            st.caption("Den Gesamtdownload gibt es, sobald alle vier Teile für diesen Ort und dieses Jahr berechnet sind.")
            return
        temperatur = common.ergebnis("wetter")["temperatur"]
        wind = common.ergebnis("wind")["tabelle"]
        common.download("Alles zusammen herunterladen", pd.DataFrame({
            "Datum": temperatur.index,
            "Umgebungstemperatur in °C": temperatur,
            "Windgeschwindigkeit in m/s": wind["Windgeschwindigkeit in m/s"],
            "Vorlauftemperatur in °C": vorlauf(kennlinie, temperatur),
            "Photovoltaik in kW": pv,
            "Solarthermie in kW": waerme,
            "Windkraft in kW": wind["el. Leistung in kW"]}),
            f"Wetterdaten_{ort.stadt}_{ort.jahr}.xlsx", key="dl_gesamt")


# %% Seite

def app():
    design.seitenkopf("Rechner für erneuerbare Energien",
                      "Stündliche Erträge für einen Ort und ein Jahr, mit Download als Excel-Datei.",
                      "rechner")
    ort = common.ort_oder_hinweis()

    tab_wetter, tab_pv, tab_st, tab_wind, tab_gesamt = st.tabs([
        design.reiter("Wetter", "wetter"),
        design.reiter("Photovoltaik", "photovoltaik"),
        design.reiter("Solarthermie", "solarthermie"),
        design.reiter("Windkraft", "wind"),
        "Gesamtdownload"])
    with tab_wetter:
        wetter(ort)
    with tab_pv:
        photovoltaik(ort)
    with tab_st:
        kennlinie = solarthermie(ort)
    with tab_wind:
        windkraft(ort)
    with tab_gesamt:
        gesamtdownload(ort, kennlinie)

    st.caption("Wetterdaten von [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0), "
               "Leistungskurven von [renewables.ninja](https://www.renewables.ninja/)")
