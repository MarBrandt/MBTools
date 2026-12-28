"""Gemeinsame Bausteine der Seiten."""
import folium
import pandas as pd
import streamlit as st
from folium.features import LatLngPopup
from geopy.geocoders import OpenCage
from streamlit_folium import st_folium

from core.open_meteo import fetch_weather

countries = pd.read_json("data/countries")

# gleicher Ort, gleiches Jahr und gleiche Ausrichtung werden nur einmal abgerufen
load_weather = st.cache_data(ttl=24 * 3600, max_entries=20, show_spinner="Lade Wetterdaten ...")(fetch_weather)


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


def show_map(city, coordinates):
    m = folium.Map([coordinates.latitude, coordinates.longitude], zoom_start=10)
    m.add_child(LatLngPopup())
    folium.Marker(location=[coordinates.latitude, coordinates.longitude], popup=city).add_to(m)
    st_folium(m, width=700, height=350)


def location_picker():
    """Land, Stadt, Jahr, Koordinaten und Karte; Ergebnis steht im session_state."""
    sel_col, disp_col = st.columns(2)
    country = sel_col.selectbox('Land', options=countries.columns)
    city = st.session_state["city"] = sel_col.text_input('Stadt:')
    year = st.session_state["year"] = sel_col.slider('Jahr:', min_value=1980, max_value=2024, value=2004)
    coordinates = location_coordinates(city, country)
    if coordinates is None:
        st.error("Ort nicht gefunden.")
        st.stop()
    st.session_state["Koordinaten"] = coordinates
    st.session_state["date_time_index"] = pd.date_range(f"{year}-01-01", f"{year}-12-31 23:00", freq="h")
    sel_col.markdown(f"<h3 style='text-align: center; color: red;'>Die Koordinaten von {city} lauten:</h3>", unsafe_allow_html=True)
    sel_col.markdown(f"- Breitengrad: {round(coordinates.latitude, 2)}°\n- Längengrad: {round(coordinates.longitude, 2)}°")
    with disp_col:
        show_map(city, coordinates)
