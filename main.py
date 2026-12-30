# -*- coding: utf-8 -*-
"""
Created on Sat Feb 12 10:23:19 2022

@author: Markus Brandt
"""

import streamlit as st

st.set_page_config(page_title='MB Tools',
                   page_icon='pictures/GPJoule_Logo.png',
                   layout="wide",
                   initial_sidebar_state='expanded')

from ui import common, design
from views import (heizkurve, koordinator, lastprofile, leistungskurven, rechner, start, stoffdaten,
                   waermeuebertrager)

st.markdown(design.CSS, unsafe_allow_html=True)

# Eingaben beim Seitenwechsel behalten (Streamlit löscht sie sonst)
for key in list(st.session_state):
    if key.startswith("eingabe_"):
        st.session_state[key] = st.session_state[key]

seiten = [
    st.Page(rechner.app, title="Erneuerbare Energien", icon=":material/solar_power:", url_path="rechner"),
    st.Page(lastprofile.app, title="Lastprofile", icon=":material/electric_bolt:", url_path="lastprofile"),
    st.Page(heizkurve.app, title="Heizkurve", icon=":material/thermostat:", url_path="heizkurve"),
    st.Page(waermeuebertrager.app, title="Wärmeübertrager", icon=":material/swap_horiz:", url_path="waermeuebertrager"),
    st.Page(stoffdaten.app, title="Stoffdaten und Kreisprozesse", icon=":material/water_drop:", url_path="stoffdaten"),
    st.Page(leistungskurven.app, title="Leistungskurven", icon=":material/wind_power:", url_path="leistungskurven"),
    st.Page(koordinator.app, title="Koordinator", icon=":material/location_on:", url_path="koordinator"),
]
startseite = st.Page(lambda: start.app(seiten), title="Start", icon=":material/home:", url_path="start", default=True)
page = st.navigation([startseite] + seiten)

st.logo('pictures/gp_logo_sidebar.png', size="large", icon_image='pictures/GPJoule_Logo.png')
with st.sidebar:
    # liegt unsichtbar über dem Logo; der Link von st.logo würde die App neu laden und alle Eingaben löschen
    with st.container(key="logolink"):
        st.page_link(startseite, label="Zur Startseite")
    common.ortswahl()
    st.caption("Nur für eine erste Einschätzung. Werte vor einer genaueren Planung prüfen.")

page.run()
