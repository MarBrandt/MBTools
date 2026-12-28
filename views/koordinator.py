"""Adressen aus einer Excel-Liste in Koordinaten umwandeln."""
import numpy as np
import pandas as pd
import streamlit as st

from ui import common, design


def app():
    design.seitenkopf("Der Koordinator",
                      "Ermittelt Längen- und Breitengrade zu einer Adressliste, zum Beispiel für QGIS.", "koordinator")
    ort = common.ort_oder_hinweis()

    links, rechts = st.columns(2)
    with links, design.karte("gemeinde"):
        st.subheader("1. Gemeinde prüfen")
        st.markdown(f"Alle Adressen werden in **{ort.stadt}** gesucht. Ändern kannst du den Ort in der Seitenleiste.")
        common.show_map(ort, hoehe=300)

    with rechts, design.karte("liste"):
        st.subheader("2. Adressliste hochladen")
        uploaded_file = st.file_uploader("Excel-Datei mit Straßen und Hausnummern", type=["xlsx"])
        if uploaded_file is None:
            return
        df = pd.read_excel(uploaded_file)

        st.subheader("3. Spalten zuordnen")
        col1, col2 = st.columns(2)
        street_column = col1.selectbox("Straße", options=df.columns)
        hnr_column = col2.selectbox("Hausnummer", options=df.columns)
        st.caption(f"{len(df)} Adressen in der Liste")

        if st.button("Koordinaten ermitteln", type="primary"):
            df["latitude"] = np.nan
            df["longitude"] = np.nan
            n = 0   # Zählt die Anzahl nicht gefundener Adressen
            progress_bar = st.progress(0.0, text="Suche Adressen ...")
            for i, (index, row) in enumerate(df.iterrows(), start=1):
                try:
                    coordinates = common.location_coordinates(
                        "{}, {} {}".format(ort.stadt, row[street_column], row[hnr_column]), ort.land)
                    df.loc[index, "longitude"] = coordinates.longitude
                    df.loc[index, "latitude"] = coordinates.latitude
                except Exception:   # nicht gefunden oder nicht erreichbar: Zeile bleibt leer
                    n += 1
                progress_bar.progress(i / len(df), text=f"{i} von {len(df)} Adressen")
            progress_bar.empty()
            common.ergebnis_speichern("koordinaten", ort, (uploaded_file.file_id, street_column, hnr_column),
                                      tabelle=df, fehlend=n)

    ergebnis = common.ergebnis("koordinaten")
    if ergebnis is None or ergebnis["ort"] != ort or \
            ergebnis["eingaben"] != (uploaded_file.file_id, street_column, hnr_column):
        return
    with design.karte("ergebnis"):
        st.subheader("4. Ergebnis herunterladen")
        gefunden = len(ergebnis["tabelle"]) - ergebnis["fehlend"]
        st.markdown(f"**{gefunden} von {len(ergebnis['tabelle'])}** Adressen gefunden.")
        if ergebnis["fehlend"]:
            st.warning(f"Nicht gefunden: {ergebnis['fehlend']}. Diese Koordinaten sind in der Datei leer. "
                       "Trage sie von Hand ein oder prüfe die Schreibweise.")
        st.dataframe(ergebnis["tabelle"], hide_index=True, height=280)
        common.download("Koordinaten herunterladen", ergebnis["tabelle"],
                        f"Koordinatorergebnisse_{ort.stadt}.xlsx", key="dl_koordinaten")
