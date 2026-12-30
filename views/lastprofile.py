"""Lastprofile: BDEW-Standardlastprofile. Der Bereich für einzelne Gebäude steht in einzelgebaeude.py."""
import datetime

import pandas as pd
import streamlit as st

from core import calculations
from ui import common, design
from views import einzelgebaeude

holidays = {
    datetime.date(2019, 1, 1): "Neujahr",
    datetime.date(2019, 4, 15): "Karfreitag",
    datetime.date(2019, 4, 18): "Ostermontag",
    datetime.date(2019, 5, 1): "Karfreitag",
    datetime.date(2019, 5, 26): "Christi Himmelfahrt",
    datetime.date(2019, 6, 6): "Pfingstmontag",
    datetime.date(2019, 10, 3): "Tag der deutschen Einheit",
    datetime.date(2019, 10, 31): "Reformationstag",
    datetime.date(2019, 12, 25): "1. Weihnachtsfeiertag",
    datetime.date(2019, 12, 26): "2. Weihnachtsfeiertag",
}

STROM = {
    "g0": "G0 Gewerbe allgemein",
    "g1": "G1 Gewerbe werktags 8–18 Uhr",
    "g2": "G2 Gewerbe, Verbrauch vor allem abends",
    "g3": "G3 Gewerbe durchlaufend",
    "g4": "G4 Laden, Friseur",
    "g5": "G5 Bäckerei mit Backstube",
    "g6": "G6 Wochenendbetrieb",
    "g7": "G7 Mobilfunksendestation",
    "l0": "L0 Landwirtschaft allgemein",
    "l1": "L1 Milchwirtschaft, Nebenerwerbs-Tierzucht",
    "l2": "L2 Übrige Landwirtschaft",
    "h0_dyn": "H0 Haushalt, dynamisiert",
}

WAERME = {
    "efh": "EFH Einfamilienhaus",
    "mfh": "MFH Mehrfamilienhaus",
    "gmk": "GMK Metall und Kfz",
    "gha": "GHA Einzel- und Großhandel",
    "gko": "GKO Behörden, Banken, Versicherungen",
    "gbd": "GBD Sonstige Dienstleistungen",
    "gga": "GGA Gaststätten",
    "gbh": "GBH Beherbergung",
    "gwa": "GWA Wäschereien, Reinigungen",
    "ggb": "GGB Gartenbau",
    "gba": "GBA Backstube",
    "gpd": "GPD Papier und Druck",
    "gmf": "GMF Haushaltsähnliches Gewerbe",
    "ghd": "GHD Summe Gewerbe, Handel, Dienstleistung",
}

KNOPF = "Lastprofile berechnen"


def bedarfe(titel, profile, name):
    """Karte mit einem Eingabefeld je Profil, zwei je Zeile"""
    werte = {}
    with design.karte(name):
        st.subheader(titel)
        st.caption("Jahresbedarf in kWh")
        keys = list(profile)
        for i in range(0, len(keys), 2):
            for spalte, key in zip(st.columns(2, vertical_alignment="bottom"), keys[i:i + 2]):
                werte[key] = spalte.number_input(profile[key], min_value=0, step=500,
                                                 key=design.eingabe(f"bedarf_{key}", 0))
    return werte


def standardlastprofile():
    ort = common.ort_oder_hinweis()

    links, rechts = st.columns(2)
    with links:
        strom = bedarfe("Strombedarf", STROM, "strom")
    with rechts:
        waerme = bedarfe("Wärmebedarf", WAERME, "waerme")
    eingaben = (strom, waerme)

    if st.button(KNOPF, type="primary"):
        weather = common.wetter_laden(ort)
        if weather is None:
            st.stop()
        heat_demand = calculations.bdew_heat_demand(year=ort.jahr, building_class=4, ann_demands_per_type=waerme,
                                                    holidays=holidays, temperature=weather["temperature_2m"])
        elec_demand = calculations.bdew_electricity_demand(year=ort.jahr, holidays=holidays,
                                                           ann_el_demand_per_sector=strom)
        common.ergebnis_speichern("bdew", ort, eingaben, tabelle=pd.DataFrame({
            "Datum": weather.index,
            "Wärmebedarf": heat_demand.sum(axis=1),
            "Strombedarf": elec_demand.sum(axis=1)}))

    ergebnis = common.ergebnis_oder_hinweis("bdew", eingaben, KNOPF)
    if ergebnis is None:
        return
    df = ergebnis["tabelle"]
    design.kennzahlen(("Strombedarf", df["Strombedarf"].sum() / 1000, "MWh"),
                      ("Höchste Stromlast", df["Strombedarf"].max(), "kW"),
                      ("Wärmebedarf", df["Wärmebedarf"].sum() / 1000, "MWh"),
                      ("Höchste Wärmelast", df["Wärmebedarf"].max(), "kW"))
    design.lastgaenge([(df["Strombedarf"], "Strom", "kW", design.STROM),
                       (df["Wärmebedarf"], "Wärme", "kW", design.WAERME)], key="bdew")
    alt = ergebnis["ort"]
    common.download("Lastprofile herunterladen", df, f"BDEW_Lastprofile_{alt.stadt}_{alt.jahr}.xlsx", key="dl_bdew")


BEREICHE = {"Standardlastprofile": standardlastprofile, "Einzelne Gebäude": einzelgebaeude.bereich}


def app():
    design.seitenkopf("Lastprofile",
                      "Stündliche Lastgänge: Standardlastprofile (BDEW) aus dem Jahresbedarf für viele Verbraucher, oder "
                      "ein Modell mit Nutzerverhalten für einzelne Gebäude mit Wärme, Kälte und Strom.", "lastprofile")
    bereich = design.umschalter(st.segmented_control, "Bereich", list(BEREICHE), "last_bereich",
                                label_visibility="collapsed")
    BEREICHE[bereich]()
