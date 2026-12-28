# -*- coding: utf-8 -*-
"""
Created on Sat Feb 12 10:23:19 2022

@author: Markus Brandt
"""

from PIL import Image  # Paket zum Laden eines png für das favicon
import streamlit as st
page_icon = Image.open('pictures/GPJoule_Logo.png')
st.set_page_config(page_title='MB Tools',
                   page_icon=page_icon,
                   layout="wide",
                   initial_sidebar_state='expanded',
                   menu_items={
                       'Get Help': 'https://www.gp-joule.de/',
                       'Report a bug': 'https://www.gp-joule.de/',
                       'About': 'https://www.gp-joule.de/'})


from views import koordinator, lastprofile, leistungskurven, rechner





# %% Hide Menu

hide_streamlit_style = """
<style>
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
</style>
"""
st.markdown(hide_streamlit_style, unsafe_allow_html=True) 


# %% Sidebar

st.sidebar.image('pictures/gp_logo.jpg')
st.sidebar.markdown("<h2 style='text-align: center; color: red;'>MB Tools</h2>", unsafe_allow_html=True)
st.sidebar.markdown("<center>Hilfsmittel zur Simulation von Energiesystemen</center>", unsafe_allow_html=True)
st.sidebar.markdown("")
st.sidebar.markdown("Wähle aus einer Handvoll Tools, die dir das Arbeiten mit Energiesystemen erleichtern sollen!")

page = st.navigation([
    st.Page(rechner.app, title="Rechner für erneuerbare Energien", url_path="rechner", default=True),
    st.Page(koordinator.app, title="Der Koordinator", url_path="koordinator"),
    st.Page(lastprofile.app, title="BDEW Standardlastprofile", url_path="lastprofile"),
    st.Page(leistungskurven.app, title="Leistungskurven von WKAs", url_path="leistungskurven"),
])
page.run()
