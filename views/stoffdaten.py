"""Stoffwerte von Reinstoffen mit Zustandsdiagramm und Sättigungstabelle."""
import math

import streamlit as st

from core import stoffdaten
from core.stoffdaten import ATMOSPHAERE, STOFFE, StoffdatenError
from ui import common, design

PAARE = {
    "p und T": ("p", "T"),
    "p und x": ("p", "x"),
    "T und x": ("T", "x"),
    "p und h": ("p", "h"),
    "p und s": ("p", "s"),
}
ABSOLUT, UEBERDRUCK = "bar (absolut)", "bar (Überdruck)"

zustand = st.cache_data(max_entries=500, show_spinner=False)(stoffdaten.zustand)
saettigungslinie = st.cache_data(show_spinner=False)(stoffdaten.saettigungslinie)
isolinien = st.cache_data(show_spinner="Berechne Diagramm ...")(stoffdaten.isolinien)
saettigungstabelle = st.cache_data(max_entries=50, show_spinner=False)(stoffdaten.saettigungstabelle)


def geltend(wert, einheit="", ziffern=5):
    """Zahl mit fester Anzahl geltender Ziffern, denn Dichten reichen von 0,08 bis über 1000 kg/m³"""
    if not math.isfinite(wert):
        return "–"
    stellen = ziffern - 1 - math.floor(math.log10(abs(wert))) if wert else 2
    return design.zahl(wert, einheit, max(0, min(stellen, 8)))


def druckart_waehlen():
    """Umschalter der Druckart. Beim Wechsel werden eingegebene Drücke umgerechnet, der Zustand bleibt gleich."""
    art = design.umschalter(st.segmented_control, "Druckeingabe in", [ABSOLUT, UEBERDRUCK], "stoff_druckart")
    if art != st.session_state.get("stoff_druckart_zuletzt", ABSOLUT):
        differenz = ATMOSPHAERE if art == ABSOLUT else -ATMOSPHAERE
        for key in list(st.session_state):
            if key.startswith("eingabe_stoffwert_p_"):
                st.session_state[key] = round(st.session_state[key] + differenz, 6)
    st.session_state["stoff_druckart_zuletzt"] = art
    return art


def wert_eingeben(groesse, name, druckart, nassdampf):
    """Eingabefeld einer Größe mit passender Vorgabe je Stoff; Druck wird absolut zurückgegeben"""
    stoff = STOFFE[name]
    key = f"stoffwert_{groesse}_{name}"
    if groesse == "p":
        abzug = ATMOSPHAERE if druckart == UEBERDRUCK else 0.0
        wert = st.number_input(f"Druck p in {druckart}", step=1.0, format="%.4f",
                               key=design.eingabe(key, round(stoff.p - abzug, 6)))
        return round(wert + abzug, 6)
    if groesse == "T":
        if nassdampf and stoff.t > stoffdaten.grenzen(name)["t_krit"]:
            # 20 °C wäre hier überkritisch, deshalb eigenes Feld mit der Siedetemperatur bei Umgebungsdruck
            siedetemperatur = round(zustand(name, p=ATMOSPHAERE, x=1.0)["T"], 1)
            return st.number_input("Temperatur T in °C", step=1.0, format="%.2f",
                                   key=design.eingabe(key + "_nassdampf", siedetemperatur))
        return st.number_input("Temperatur T in °C", step=1.0, format="%.2f", key=design.eingabe(key, stoff.t))
    if groesse == "x":
        return st.number_input("Dampfgehalt x (0 bis 1)", min_value=0.0, max_value=1.0, step=0.05, format="%.3f",
                               key=design.eingabe(key, 1.0))
    # Vorgabe für h und s ist der Zustand aus den Vorgaben für p und T
    vorgabe = zustand(name, p=stoff.p, T=stoff.t)[groesse]
    if groesse == "h":
        return st.number_input("Enthalpie h in kJ/kg", step=10.0, format="%.1f",
                               key=design.eingabe(key, round(vorgabe, 1)))
    return st.number_input("Entropie s in kJ/(kg·K)", step=0.1, format="%.4f",
                           key=design.eingabe(key, round(vorgabe, 4)))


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
        st.dataframe(tabelle.style.format(geltend), hide_index=True, width="stretch")
        st.caption("′ siedende Flüssigkeit, ″ Sattdampf")
        dateiname = STOFFE[name].coolprop
        common.download("Sättigungstabelle herunterladen", tabelle, f"Saettigung_{dateiname}.xlsx", key="dl_saettigung")


def app():
    design.seitenkopf("Stoffdaten", "Wähle einen Stoff und gib zwei Größen ein. Du erhältst sofort die Stoffwerte "
                      "und den Zustandspunkt im Diagramm.", "wetter")

    with design.karte("stoffeingabe"):
        links, rechts = st.columns(2)
        with links:
            name = st.selectbox("Stoff", list(STOFFE), key=design.eingabe("stoff", list(STOFFE)[0]))
            druckart = druckart_waehlen()
        with rechts:
            paar = PAARE[design.umschalter(st.segmented_control, "Bekannte Größen", list(PAARE), "stoff_paar")]
            eingabe = {}
            for spalte, groesse in zip(st.columns(2), paar):
                with spalte:
                    eingabe[groesse] = wert_eingeben(groesse, name, druckart, "x" in paar)

    punkt = None
    try:
        punkt = zustand(name, **eingabe)
    except StoffdatenError as error:
        st.warning(f"{error}\n\n{stoffdaten.bereich_text(name)}")
    if punkt:
        ergebnis_zeigen(punkt)

    linie, linien = saettigungslinie(name), isolinien(name)
    design.diagrammkarte(f"Zustandsdiagramm {name}", {
        "T-s": lambda: design.zustandsdiagramm(linie, linien, punkt, "s", "T"),
        "h-s": lambda: design.zustandsdiagramm(linie, linien, punkt, "s", "h"),
        "log p-h": lambda: design.zustandsdiagramm(linie, linien, punkt, "h", "p")}, "stoffdaten")

    st.caption("Ein Klick in der Legende blendet eine Linienart aus oder ein. Mit der Maus einen Bereich aufziehen "
               "vergrößert ihn, ein Doppelklick setzt den Ausschnitt zurück.")

    tabelle_zeigen(name)

    st.caption(f"Nullpunkt für {name}: {STOFFE[name].nullpunkt}. Enthalpie, Entropie und innere Energie hängen vom "
               "Nullpunkt ab. Vergleiche zwischen verschiedenen Quellen deshalb nur Differenzen.")
    st.caption("Überdruck ist auf 1,01325 bar bezogen. Ergebnisse, Diagramm und Tabelle verwenden immer den absoluten "
               "Druck. „–“ bedeutet: für diesen Zustand nicht definiert oder in CoolProp nicht verfügbar.")
    st.caption("Berechnet mit [CoolProp](http://www.coolprop.org/), Diagrammlinien mit "
               "[fluprodia](https://github.com/fwitte/fluprodia)")
