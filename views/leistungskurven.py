"""Vergleich der Leistungskurven von Windenergieanlagen."""
import streamlit as st

from ui import common, design


def app():
    power_curves = common.load_power_curves().set_index("speed")
    power_curves.index.name = "Windgeschwindigkeit in m/s"
    power_curves.columns = [name.replace(".", " ") for name in power_curves.columns]
    anlagen = list(power_curves.columns)

    design.seitenkopf("Leistungskurven von Windenergieanlagen",
                      "Wähle bis zu drei Anlagen und vergleiche ihre Leistungskurven.", "windpark")

    with design.karte("auswahl"):
        auswahl = [spalte.selectbox(f"Anlage {nummer}", options=anlagen,
                                    key=design.eingabe(f"wka{nummer}", anlagen[vorgabe]))
                   for nummer, spalte, vorgabe in zip((1, 2, 3), st.columns(3), (30, 70, 42))]

    # doppelt gewählte Anlagen nur einmal zeichnen
    design.leistungskurven(power_curves[list(dict.fromkeys(auswahl))])

    st.download_button("Alle Leistungskurven herunterladen (CSV)",
                       data=power_curves.to_csv().encode('utf-8'),
                       file_name='Leistungskurven_Windkraft.csv', mime='text/csv',
                       icon=":material/download:", on_click="ignore")
    st.caption("Daten von [renewables.ninja](https://www.renewables.ninja/)")
