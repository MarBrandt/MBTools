"""Stoffdaten: Reinstoffe und Kältemittel. Die übrigen Bereiche stehen in gemische.py und prozesse.py."""
import math

import streamlit as st

from core import stoffdaten
from core.stoffdaten import STOFFE, StoffdatenError
from ui import common, design, stoffeingabe
from ui.design import geltend
from views import gemische, prozesse

saettigungstabelle = st.cache_data(max_entries=50, show_spinner=False)(stoffdaten.saettigungstabelle)


def ergebnis_zeigen(z):
    design.kennzahlen(("Temperatur", z["T"], "°C"),
                      ("Druck (absolut)", geltend(z["p"], "bar"), ""),
                      ("Enthalpie h", design.zahl(z["h"], "kJ/kg", 1), ""),
                      ("Entropie s", design.zahl(z["s"], "kJ/(kg·K)", 4), ""))
    design.kennzahlen(("Dichte ρ", geltend(z["rho"], "kg/m³"), ""),
                      ("Spezifisches Volumen v", geltend(z["v"], "m³/kg"), ""),
                      ("Innere Energie u", design.zahl(z["u"], "kJ/kg", 1), ""),
                      ("Wärmekapazität cp", geltend(z["cp"], "kJ/(kg·K)", 4), ""))
    design.kennzahlen(("Phase", z["phase"], ""),
                      ("Dampfgehalt x", design.zahl(z["x"], "", 3), ""),
                      ("Dynamische Viskosität η", geltend(z["eta"], "µPa·s", 4), ""),
                      ("Wärmeleitfähigkeit λ", geltend(z["lambda"], "W/(m·K)", 4), ""))


def tabelle_zeigen(name):
    grenzen = stoffdaten.grenzen(name)
    with design.karte("saettigung"):
        st.subheader("Sättigungstabelle")
        ueber = design.umschalter(st.segmented_control, "Tabelle über", ["Druck", "Temperatur"], "stoff_tabelle")
        if ueber == "Druck":
            groesse, einheit = "p", "bar (absolut)"
            vorgaben = float(math.ceil(max(1.0, grenzen["p_tripel"]))), float(math.floor(grenzen["p_krit"] / 2)), 1.0
        else:
            groesse, einheit = "T", "°C"
            von, bis = math.ceil(grenzen["t_min"]), math.floor(grenzen["t_krit"])
            vorgaben = float(von), float(bis), float(next(s for s in (1, 2, 5, 10, 20) if (bis - von) / s <= 40))
        werte = [spalte.number_input(f"{titel} in {einheit}", format="%.3f", step=1.0,
                                     key=design.eingabe(f"saettigung_{titel}_{groesse}_{name}", vorgabe))
                 for spalte, titel, vorgabe in zip(st.columns(3), ("Von", "Bis", "Schrittweite"), vorgaben)]
        try:
            tabelle = saettigungstabelle(name, groesse, *werte)
        except StoffdatenError as error:
            st.warning(str(error))
            return
        design.tabelle(tabelle)
        st.caption("′ siedende Flüssigkeit, ″ Sattdampf")
        dateiname = STOFFE[name].coolprop.replace(".mix", "")
        common.download("Sättigungstabelle herunterladen", tabelle, f"Saettigung_{dateiname}.xlsx", key="dl_saettigung")


def reinstoffe():
    with design.karte("stoffeingabe"):
        links, rechts = st.columns(2)
        with links:
            name = st.selectbox("Stoff", list(STOFFE), key=design.eingabe("stoff", list(STOFFE)[0]))
            druckart = stoffeingabe.druckart_waehlen()
        with rechts:
            eingabe = stoffeingabe.zustand_eingeben(name, druckart)

    punkte = []
    try:
        z = stoffeingabe.zustand(name, **eingabe)
        punkte = [("", z)]
        ergebnis_zeigen(z)
    except StoffdatenError as error:
        st.warning(f"{error}\n\n{stoffdaten.bereich_text(name)}")

    stoffeingabe.diagramm(name, f"Zustandsdiagramm {name}", punkte, "stoffdaten")
    tabelle_zeigen(name)
    stoffeingabe.hinweise(name)


BEREICHE = {
    "Reinstoffe und Kältemittel": reinstoffe,
    "Feuchte Luft": gemische.feuchte_luft,
    "Wasser-Glykol": gemische.glykol,
    "Gasgemische": gemische.gasgemisch,
    "Prozesse": prozesse.bereich,
}


def app():
    design.seitenkopf("Stoffdaten und Kreisprozesse", "Stoffwerte, Zustandsdiagramme und einfache Prozesse. Wähle einen Bereich und gib "
                      "die bekannten Größen ein, das Ergebnis erscheint sofort.", "wetter")
    bereich = design.umschalter(st.segmented_control, "Bereich", list(BEREICHE), "stoff_bereich",
                                label_visibility="collapsed")
    BEREICHE[bereich]()
