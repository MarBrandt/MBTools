"""Bereiche der Seite „Stoffdaten und Kreisprozesse“: feuchte Luft, Wasser-Glykol und Gasgemische."""
import streamlit as st

from core import gemische
from core.stoffdaten import ATMOSPHAERE, StoffdatenError
from ui import common, design, stoffeingabe
from ui.design import geltend

COOLPROP = "Berechnet mit [CoolProp](http://www.coolprop.org/)"

hx_linien = st.cache_data(max_entries=50, show_spinner="Berechne Diagramm ...")(gemische.hx_linien)
glykol_tabelle = st.cache_data(max_entries=100, show_spinner=False)(gemische.glykol_tabelle)
gas = st.cache_data(max_entries=200, show_spinner=False)(gemische.gasgemisch)


# %% Feuchte Luft

def _hx_ansicht(p, z):
    """Linien und Punkte für einen Ausschnitt, der den Zustand enthält"""
    t_min, t_max, x_max = -20, 50, 30
    if z:
        t_min = min(t_min, int(z["T"] // 10) * 10 - 10)
        t_max = max(t_max, int(z["T"] // 10) * 10 + 20)
        x_max = max(x_max, int(z["x"] * 1.2 // 10) * 10 + 10)
    linien = hx_linien(p, t_min, t_max, x_max)
    if not z:
        return design.hx_diagramm(linien, None, t_min, t_max, x_max)

    def ort(t, x, h):
        return x, h - gemische.R0 * x / 1000, t

    x, y, _ = ort(z["T"], z["x"], z["h"])
    punkt = {"T": z["T"], "x": x, "y": y, "tau": None, "feuchtkugel": None}
    for schluessel in ("tau", "feuchtkugel"):
        if z[schluessel] == z[schluessel]:      # nicht NaN
            try:
                s = gemische.feuchte_luft(p, z[schluessel], "Relative Feuchte φ in %", 100.0)
                punkt[schluessel] = ort(s["T"], s["x"], s["h"])
            except StoffdatenError:
                pass
    return design.hx_diagramm(linien, punkt, t_min, t_max, x_max)


def feuchte_luft():
    vorgaben = dict(zip(gemische.FEUCHTE, (50.0, 7.0, 9.0, 14.0)))
    with design.karte("luft"):
        links, rechts = st.columns(2)
        with links:
            druckart = stoffeingabe.druckart_waehlen()
            p = stoffeingabe.druck_eingeben("Luftdruck", "luft", ATMOSPHAERE, druckart)
        with rechts:
            groesse = st.selectbox("Bekannte Feuchtegröße", list(gemische.FEUCHTE),
                                   key=design.eingabe("luft_groesse", list(gemische.FEUCHTE)[0]))
            spalten = st.columns(2)
            t = spalten[0].number_input("Temperatur T in °C", step=1.0, format="%.2f",
                                        key=design.eingabe("luft_T", 20.0))
            wert = spalten[1].number_input(groesse, step=1.0, format="%.2f",
                                           key=design.eingabe(f"luft_{groesse}", vorgaben[groesse]))
    z = None
    try:
        z = gemische.feuchte_luft(p, t, groesse, wert)
    except StoffdatenError as error:
        st.warning(str(error))
    if z:
        design.kennzahlen(("Relative Feuchte φ", z["phi"], "%"),
                          ("Absolute Feuchte x", z["x"], "g/kg"),
                          ("Enthalpie h", z["h"], "kJ/kg"),
                          ("Taupunkt", z["tau"], "°C"))
        design.kennzahlen(("Feuchtkugeltemperatur", z["feuchtkugel"], "°C"),
                          ("Dichte ρ (feuchte Luft)", geltend(z["rho"], "kg/m³", 4), ""),
                          ("Volumen je kg trockene Luft", geltend(z["v"], "m³/kg", 4), ""),
                          ("Dampfdruck des Wassers", z["p_dampf"], "mbar"))
    if z or 0.1 <= p <= 50:
        design.diagrammkarte(f"h-x-Diagramm bei {geltend(p, 'bar (absolut)')}",
                             {"h-x (Mollier)": lambda: _hx_ansicht(p, z)}, "hx")
    st.caption("Absolute Feuchte und Enthalpie gelten je kg trockene Luft. Nullpunkt der Enthalpie: trockene Luft und "
               "flüssiges Wasser bei 0 °C. Unter 0 °C bezieht sich die relative Feuchte auf Eis.")
    st.caption(COOLPROP)


# %% Wasser-Glykol

STOFFWERTE = {      # Ansicht: (Spalte, Name, Einheit)
    "Dichte": ("rho", "Dichte", "kg/m³"),
    "Wärmekapazität": ("cp", "Wärmekapazität", "kJ/(kg·K)"),
    "Viskosität": ("nu", "Kinematische Viskosität", "mm²/s"),
    "Wärmeleitfähigkeit": ("lambda", "Wärmeleitfähigkeit", "W/(m·K)"),
}
SPALTEN = {
    "T": "Temperatur in °C", "rho": "Dichte in kg/m³", "cp": "Wärmekapazität in kJ/(kg·K)",
    "rho_cp": "Wärmekapazität in kWh/(m³·K)", "eta": "Dynamische Viskosität in mPa·s",
    "nu": "Kinematische Viskosität in mm²/s", "lambda": "Wärmeleitfähigkeit in W/(m·K)", "Pr": "Prandtl-Zahl",
}


def glykol():
    with design.karte("glykol"):
        spalten = st.columns(3)
        art = spalten[0].selectbox("Frostschutzmittel", list(gemische.GLYKOL),
                                   key=design.eingabe("glykol_art", "Ethylenglykol"))
        anteil = spalten[1].number_input("Glykolanteil in Masse-%", min_value=0.0, max_value=60.0, step=5.0,
                                         format="%.1f", key=design.eingabe("glykol_anteil", 30.0))
        t = spalten[2].number_input("Temperatur in °C", step=1.0, format="%.1f", key=design.eingabe("glykol_T", 20.0))
    z = None
    try:
        z = gemische.glykol(art, anteil, t)
    except StoffdatenError as error:
        st.warning(str(error))
    if z:
        design.kennzahlen(("Gefriertemperatur", design.zahl(z["frost"], "°C", 1), ""),
                          ("Dichte ρ", design.zahl(z["rho"], "kg/m³", 1), ""),
                          ("Wärmekapazität cp", design.zahl(z["cp"], "kJ/(kg·K)", 3), ""),
                          ("Wärmekapazität je m³", design.zahl(z["rho_cp"], "kWh/(m³·K)", 3), ""))
        design.kennzahlen(("Dynamische Viskosität η", geltend(z["eta"], "mPa·s", 3), ""),
                          ("Kinematische Viskosität ν", geltend(z["nu"], "mm²/s", 3), ""),
                          ("Wärmeleitfähigkeit λ", geltend(z["lambda"], "W/(m·K)", 3), ""),
                          ("Prandtl-Zahl", geltend(z["Pr"], "", 3), ""))

    tabelle = glykol_tabelle(art, anteil)
    gewaehlt = f"{geltend(anteil, '%', 3 if anteil % 1 else 2)} {art}"

    def bild(spalte, name, einheit):
        kurven = {f"{a} %": glykol_tabelle(art, float(a)) for a in (0, 20, 30, 40, 50, 60) if a != anteil}
        kurven[gewaehlt] = tabelle
        return design.kurvenschar({n: (df["T"].to_numpy(), df[spalte].to_numpy()) for n, df in kurven.items()},
                                  gewaehlt, (t, z[spalte]) if z else None, name, einheit,
                                  logarithmisch=spalte == "nu")

    design.diagrammkarte(f"Stoffwerte {art} über der Temperatur",
                         {ansicht: lambda a=angaben: bild(*a) for ansicht, angaben in STOFFWERTE.items()}, "glykol")
    with design.karte("glykoltabelle"):
        st.subheader("Tabelle")
        ausgabe = tabelle[list(SPALTEN)].rename(columns=SPALTEN)
        design.tabelle(ausgabe, 4)
        common.download("Tabelle herunterladen", ausgabe, f"{art}_{anteil:g}_Prozent.xlsx", key="dl_glykol")
    st.caption("Gilt für reine Mischungen aus Wasser und Glykol. Handelsübliche Produkte enthalten Zusätze und weichen "
               "etwas ab, maßgebend ist das Datenblatt. Achtung: Hersteller geben den Anteil oft in Volumen-% an.")
    st.caption(COOLPROP)


# %% Gasgemische

def _vorlage(name):
    for komponente, anteil in zip(gemische.KOMPONENTEN, gemische.VORLAGEN[name]):
        st.session_state[f"eingabe_gas_{komponente}"] = anteil


def gasgemisch():
    with design.karte("gas"):
        st.markdown("**Vorlage übernehmen**")
        with st.container(horizontal=True):
            for name in gemische.VORLAGEN:
                st.button(name, on_click=_vorlage, args=(name,), key=f"vorlage_{name}")
        anteile = []
        start = gemische.VORLAGEN["Erdgas H"]
        for spalte, komponente, vorgabe in zip(st.columns(6), gemische.KOMPONENTEN, start):
            anteile.append(spalte.number_input(f"{komponente} in Mol-%", min_value=0.0, max_value=100.0, step=1.0,
                                               format="%.2f", key=design.eingabe(f"gas_{komponente}", vorgabe)))
        st.caption(f"Summe: {design.zahl(sum(anteile))} Mol-%")
        spalten = st.columns(3)
        with spalten[0]:
            druckart = stoffeingabe.druckart_waehlen()
        with spalten[1]:
            p = stoffeingabe.druck_eingeben("Druck p", "gas", 50.0, druckart)
        t = spalten[2].number_input("Temperatur T in °C", step=1.0, format="%.2f", key=design.eingabe("gas_T", 20.0))
    try:
        z = gas(tuple(anteile), p, t)
    except StoffdatenError as error:
        st.warning(str(error))
        return
    design.kennzahlen(("Dichte ρ", geltend(z["rho"], "kg/m³", 4), ""),
                      ("Realgasfaktor Z", design.zahl(z["Z"], "", 3), ""),
                      ("Wärmekapazität cp", geltend(z["cp"], "kJ/(kg·K)", 4), ""),
                      ("Verhältnis cp/cv", design.zahl(z["kappa"], "", 3), ""))
    design.kennzahlen(("Schallgeschwindigkeit", design.zahl(z["schall"], "m/s", 0), ""),
                      ("Dynamische Viskosität η", geltend(z["eta"], "µPa·s", 3), ""),
                      ("Molare Masse", design.zahl(z["M"], "g/mol", 2), ""),
                      ("Normdichte", geltend(z["rho_norm"], "kg/m³", 4), ""))
    design.kennzahlen(("Brennwert Hs", z["Hs"], "kWh/m³"), ("Heizwert Hi", z["Hi"], "kWh/m³"),
                      ("Heizwert Hi je kg", z["Hi_kg"], "kWh/kg"), ("Wobbe-Index Ws", z["Ws"], "kWh/m³"))
    st.caption("Brennwert, Heizwert, Wobbe-Index und Normdichte gelten je Normkubikmeter (0 °C, 1,01325 bar), "
               "Verbrennung bei 25 °C nach ISO 6976. Die Vorlagen sind typische Beispiele, keine Lieferwerte.")
    st.caption("Die Viskosität von Gemischen ist eine Näherung. Eine Wärmeleitfähigkeit fehlt, weil CoolProp sie bei "
               "Gemischen mit Wasserstoff deutlich zu hoch angibt.")
    st.caption(COOLPROP)
