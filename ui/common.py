"""Gemeinsame Bausteine der Seiten: Ort, Karte, Zwischenspeicher, Ergebnisse."""
from collections import namedtuple

import folium
import pandas as pd
import streamlit as st
from folium.features import LatLngPopup
from geopy.exc import GeopyError
from geopy.geocoders import OpenCage
from streamlit_folium import st_folium

from core import export
from core.open_meteo import WeatherError, fetch_weather
from ui.design import WAERME, eingabe, zahl

countries = pd.read_json("data/countries")

Ort = namedtuple("Ort", "stadt land jahr lat lon")

# gleicher Ort, gleiches Jahr und gleiche Ausrichtung werden nur einmal abgerufen
load_weather = st.cache_data(ttl=24 * 3600, max_entries=20, show_spinner="Lade Wetterdaten ...")(fetch_weather)
to_excel = st.cache_data(max_entries=20, show_spinner="Erstelle Excel-Datei ...")(export.to_excel)


@st.cache_data
def load_power_curves():
    return pd.read_csv("data/wind_power_curves.csv")


@st.cache_data(show_spinner=False)
def location_coordinates(city, country):
    try:
        key = st.secrets["opencage_api_key"]
    except (KeyError, FileNotFoundError):
        st.error("OpenCage-Schlüssel fehlt: bitte in .streamlit/secrets.toml eintragen.")
        st.stop()
    return OpenCage(api_key=key).geocode(city + "," + country, timeout=10)


# %% Ort und Jahr

def ortswahl():
    """Eingaben in der Seitenleiste, gültig für alle Seiten. Ergebnis: st.session_state["ort"]"""
    st.session_state["ort"] = None
    st.subheader("Ort und Jahr")
    stadt = st.text_input("Stadt", key=eingabe("stadt", ""), placeholder="z. B. Reußenköge").strip()
    land = st.selectbox("Land", options=list(countries.columns), key=eingabe("land", countries.columns[0]))
    jahr = st.slider("Jahr", min_value=1980, max_value=2024, key=eingabe("jahr", 2004),
                     help="Für das Kalkulationstool und TOP-Energy ist 2004 voreingestellt.")
    if not stadt:
        return
    try:
        treffer = location_coordinates(stadt, land)
    except GeopyError as error:
        st.error(f"Die Ortssuche ist nicht erreichbar: {error}")
        return
    if treffer is None:
        st.error("Ort nicht gefunden. Bitte Schreibweise und Land prüfen.")
        return
    st.session_state["ort"] = Ort(stadt, land, jahr, treffer.latitude, treffer.longitude)
    st.caption(f"Breitengrad {zahl(treffer.latitude)}°, Längengrad {zahl(treffer.longitude)}°")


def ort_oder_hinweis():
    """Gewählter Ort; ohne Ort endet die Seite hier mit einem Hinweis."""
    ort = st.session_state["ort"]
    if ort is None:
        st.info("Gib links in der Seitenleiste eine Stadt ein, um zu beginnen.", icon=":material/location_on:")
        st.stop()
    return ort


def show_map(ort, hoehe=340):
    m = folium.Map([ort.lat, ort.lon], zoom_start=10)
    m.add_child(LatLngPopup())
    # gezeichneter Punkt statt folium.Marker: dessen Bild lädt beim ersten Aufruf oft nicht, dann steht dort „Marker“
    folium.CircleMarker(location=[ort.lat, ort.lon], popup=ort.stadt, radius=9, color="#FFFFFF", weight=3,
                        fill=True, fill_color=WAERME, fill_opacity=1).add_to(m)
    st_folium(m, height=hoehe, use_container_width=True, returned_objects=[], key="karte_ort")


def wetter_laden(ort, **ausrichtung):
    """Wetterdaten oder None mit Fehlermeldung"""
    try:
        return load_weather(lat=ort.lat, lon=ort.lon, year=ort.jahr, **ausrichtung)
    except WeatherError as error:
        st.error(str(error))
        return None


# %% Ergebnisse

def ergebnis_speichern(name, ort, eingaben, **daten):
    """Ergebnis zusammen mit Ort und Eingaben merken, mit denen es berechnet wurde."""
    st.session_state["ergebnis_" + name] = {"ort": ort, "eingaben": eingaben, **daten}


def ergebnis(name):
    return st.session_state.get("ergebnis_" + name)


def ist_aktuell(name, ort):
    gespeichert = ergebnis(name)
    return gespeichert is not None and gespeichert["ort"] == ort


def ergebnis_oder_hinweis(name, eingaben, knopf):
    """Gespeichertes Ergebnis; weist auf fehlende oder veraltete Ergebnisse hin."""
    gespeichert = ergebnis(name)
    if gespeichert is None:
        st.info(f"Noch kein Ergebnis. Prüfe die Eingaben und wähle „{knopf}“.", icon=":material/arrow_back:")
    elif gespeichert["ort"] != st.session_state["ort"]:
        alt = gespeichert["ort"]
        st.warning(f"Diese Ergebnisse gelten für {alt.stadt} {alt.jahr}. Für den neuen Ort oder das neue Jahr "
                   f"wähle „{knopf}“.", icon=":material/history:")
    elif gespeichert["eingaben"] != eingaben:
        st.warning(f"Die Eingaben wurden geändert. Zum Aktualisieren wähle „{knopf}“.", icon=":material/history:")
    return gespeichert


def download(label, df, dateiname, key):
    st.download_button(label, data=to_excel(df), file_name=dateiname, key=key, icon=":material/download:",
                       on_click="ignore")
