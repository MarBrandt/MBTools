"""Bereich „Prozesse“ der Seite „Stoffdaten und Kreisprozesse“: Drossel, Verdichter, Turbine und Wärmepumpe."""
import pandas as pd
import streamlit as st

from core import prozesse, stoffdaten
from core.stoffdaten import KAELTEMITTEL, STOFFE, StoffdatenError
from ui import common, design, stoffeingabe
from ui.design import geltend

waermepumpe_rechnen = st.cache_data(max_entries=100, show_spinner="Berechne Kreis ...")(prozesse.waermepumpe)

SPALTEN = {"T": "Temperatur in °C", "p": "Druck in bar (absolut)", "h": "Enthalpie in kJ/kg",
           "s": "Entropie in kJ/(kg·K)", "v": "Volumen in m³/kg", "x": "Dampfgehalt", "phase": "Phase"}


def _zustaende_zeigen(namen, zustaende, dateiname):
    tabelle = pd.DataFrame([{"Punkt": name, **{titel: z[k] for k, titel in SPALTEN.items()}}
                            for name, z in zip(namen, zustaende)])
    with design.karte("prozesstabelle"):
        st.subheader("Zustände")
        design.tabelle(tabelle)
        common.download("Zustände herunterladen", tabelle, dateiname, key="dl_prozess")


def _wirkungsgrad(key, vorgabe):
    return st.number_input("Isentroper Wirkungsgrad in %", min_value=10.0, max_value=100.0, step=1.0, format="%.1f",
                           key=design.eingabe(key, vorgabe)) / 100


def _einzelprozess(art, stoff, druckfaktor):
    """Drossel, Verdichter oder Turbine: Eintrittszustand und Enddruck"""
    bereich = "_" + art
    with design.karte("prozess"):
        links, rechts = st.columns(2)
        with links:
            name = st.selectbox("Stoff", list(STOFFE), key=design.eingabe(f"stoff{bereich}", stoff))
            druckart = stoffeingabe.druckart_waehlen()
        with rechts:
            eingabe = stoffeingabe.zustand_eingeben(name, druckart, "Eintrittszustand", bereich)
        spalten = st.columns(3)
        with spalten[0]:
            p2 = stoffeingabe.druck_eingeben("Enddruck p₂", f"{name}{bereich}_2",
                                             round(STOFFE[name].p * druckfaktor, 2), druckart)
        eta = None
        if art != "Drossel":
            with spalten[1]:
                eta = _wirkungsgrad(f"eta{bereich}", 75.0 if art == "Verdichter" else 80.0)
            massenstrom = spalten[2].number_input("Massenstrom in kg/h", min_value=0.0, step=100.0, format="%.1f",
                                                  key=design.eingabe(f"massenstrom{bereich}", 1000.0))
    try:
        ein = stoffeingabe.zustand(name, **eingabe)
        if art == "Drossel":
            aus = prozesse.drossel(name, ein, p2)
        elif art == "Verdichter":
            aus = prozesse.verdichter(name, ein, p2, eta)
        else:
            aus = prozesse.turbine(name, ein, p2, eta)
    except StoffdatenError as error:
        st.warning(f"{error}\n\n{stoffdaten.bereich_text(name)}")
        return

    if art == "Drossel":
        design.kennzahlen(("Austrittstemperatur", aus["T"], "°C"),
                          ("Temperaturänderung", aus["T"] - ein["T"], "K"),
                          ("Dampfgehalt am Austritt", design.zahl(aus["x"], "", 3), ""),
                          ("Phase am Austritt", aus["phase"], ""))
    else:
        arbeit = abs(aus["h"] - ein["h"])
        design.kennzahlen(("Leistung", geltend(massenstrom / 3600 * arbeit, "kW", 4), ""),
                          ("Spezifische Arbeit", design.zahl(arbeit, "kJ/kg", 1), ""),
                          ("Austrittstemperatur", aus["T"], "°C"),
                          ("Volumenstrom am Eintritt", geltend(massenstrom * ein["v"], "m³/h", 4), ""))
        if art == "Verdichter" and not ein["phase"].startswith(("gas", "Sattdampf", "über")):
            st.warning("Der Eintrittszustand ist nicht gasförmig. Verdichter vertragen in der Regel keine Flüssigkeit.")
        if art == "Turbine" and aus["x"] < 0.88:
            st.warning("Der Dampf ist am Austritt sehr nass. Üblich ist ein Dampfgehalt von mindestens etwa 0,88.")
    verlauf = [prozesse.spalten([ein, aus])]
    stoffeingabe.diagramm(name, f"{art} mit {name}", [("1", ein), ("2", aus)], f"prozess{bereich}", verlauf)
    _zustaende_zeigen(["1 Eintritt", "2 Austritt"], [ein, aus], f"{art}.xlsx")
    if art == "Drossel":
        st.caption("Gerechnet wird mit gleicher Enthalpie vor und nach der Drossel, ohne Wärmeverlust.")
    else:
        st.caption("Adiabat gerechnet, ohne mechanische und elektrische Verluste. Die gerade Linie im Diagramm "
                   "verbindet nur Ein- und Austritt.")
    stoffeingabe.hinweise(name)


def _waermepumpe():
    with design.karte("prozess"):
        spalten = st.columns(4)
        name = spalten[0].selectbox("Kältemittel", KAELTEMITTEL, key=design.eingabe("stoff_wp", "Propan (R290)"))
        t0 = spalten[1].number_input("Verdampfungstemperatur in °C", step=1.0, format="%.1f",
                                     key=design.eingabe("wp_t0", 0.0))
        tk = spalten[2].number_input("Kondensationstemperatur in °C", step=1.0, format="%.1f",
                                     key=design.eingabe("wp_tk", 50.0))
        leistung = spalten[3].number_input("Heizleistung in kW", min_value=0.1, step=1.0, format="%.1f",
                                           key=design.eingabe("wp_leistung", 10.0))
        spalten = st.columns(4)
        ueberhitzung = spalten[0].number_input("Überhitzung in K", min_value=0.0, max_value=50.0, step=1.0,
                                               format="%.1f", key=design.eingabe("wp_ueberhitzung", 5.0))
        unterkuehlung = spalten[1].number_input("Unterkühlung in K", min_value=0.0, max_value=50.0, step=1.0,
                                                format="%.1f", key=design.eingabe("wp_unterkuehlung", 5.0))
        with spalten[2]:
            eta = _wirkungsgrad("wp_eta", 70.0)
    try:
        if tk >= stoffdaten.grenzen(name)["t_krit"]:
            raise StoffdatenError("Die Kondensationstemperatur liegt über der kritischen Temperatur. Überkritische "
                                  "Kreise, wie sie bei CO₂ üblich sind, rechnet die Seite nicht.")
        e = waermepumpe_rechnen(name, t0, tk, ueberhitzung, unterkuehlung, eta, leistung)
    except StoffdatenError as error:
        st.warning(f"{error}\n\n{stoffdaten.bereich_text(name)}")
        return
    design.kennzahlen(("COP (nur Verdichter)", e["cop"], ""),
                      ("Verdichterleistung", geltend(e["p_verdichter"], "kW", 4), ""),
                      ("Leistung am Verdampfer", geltend(e["q_verdampfer"], "kW", 4), ""),
                      ("Heißgastemperatur", design.zahl(e["zustaende"][1]["T"], "°C", 1), ""))
    design.kennzahlen(("Verdampfungsdruck", e["zustaende"][0]["p"], "bar"),
                      ("Kondensationsdruck", e["zustaende"][1]["p"], "bar"),
                      ("Druckverhältnis", e["druckverhaeltnis"], ""),
                      ("Ansaugvolumenstrom", geltend(e["volumenstrom"], "m³/h", 4), ""))
    stoffeingabe.diagramm(name, f"Kreisprozess mit {name}", list(zip("1234", e["zustaende"])), "prozess_wp",
                          e["verlauf"], ("log p-h", "T-s", "h-s"))
    _zustaende_zeigen(["1 Verdichter Eintritt", "2 Verdichter Austritt", "3 vor dem Expansionsventil",
                       "4 Verdampfer Eintritt"], e["zustaende"], "Waermepumpe.xlsx")
    st.caption("Einstufiger Kreis ohne Druckverluste und ohne Verluste von Motor, Umrichter und Hilfsantrieben. "
               "Der COP einer realen Anlage ist deshalb kleiner. Verdampfungs- und Kondensationstemperatur gelten bei "
               "Gemischen am Taupunkt, die Unterkühlung zählt ab dem Siedepunkt.")
    stoffeingabe.hinweise(name)


ARTEN = {
    "Wärmepumpe": _waermepumpe,
    "Drossel": lambda: _einzelprozess("Drossel", "Wasser / Dampf", 0.1),
    "Verdichter": lambda: _einzelprozess("Verdichter", "Luft (trocken)", 8),
    "Turbine": lambda: _einzelprozess("Turbine", "Wasser / Dampf", 0.1),
}


def bereich():
    art = design.umschalter(st.segmented_control, "Prozess", list(ARTEN), "prozess_art")
    ARTEN[art]()
