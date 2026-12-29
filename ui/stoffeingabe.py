"""Eingabe von Stoff und Zustand, gemeinsam genutzt von den Bereichen der Seite „Stoffdaten und Kreisprozesse“."""
import streamlit as st

from core import stoffdaten
from core.stoffdaten import ATMOSPHAERE, STOFFE
from ui import design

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


def druck_eingeben(titel, key, vorgabe, druckart):
    """Druckfeld in der gewählten Druckart. Vorgabe und Ergebnis in bar absolut"""
    abzug = ATMOSPHAERE if druckart == UEBERDRUCK else 0.0
    wert = st.number_input(f"{titel} in {druckart}", step=1.0, format="%.4f",
                           key=design.eingabe(f"stoffwert_p_{key}", round(vorgabe - abzug, 6)))
    return round(wert + abzug, 6)


def wert_eingeben(groesse, name, druckart, nassdampf, bereich=""):
    """Eingabefeld einer Größe mit passender Vorgabe je Stoff. bereich trennt die Eingaben verschiedener Stellen."""
    stoff = STOFFE[name]
    key = f"stoffwert_{groesse}_{name}{bereich}"
    if groesse == "p":
        return druck_eingeben("Druck p", name + bereich, stoff.p, druckart)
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


def zustand_eingeben(name, druckart, titel="Bekannte Größen", bereich=""):
    """Größenpaar und zwei Werte. Ergebnis passt zu zustand(name, **eingabe)"""
    paar = PAARE[design.umschalter(st.segmented_control, titel, list(PAARE), f"stoff_paar{bereich}")]
    eingabe = {}
    for spalte, groesse in zip(st.columns(2), paar):
        with spalte:
            eingabe[groesse] = wert_eingeben(groesse, name, druckart, "x" in paar, bereich)
    return eingabe


def diagramm(name, titel, punkte, key, verlauf=(), ansichten=("T-s", "h-s", "log p-h")):
    """Karte mit den Zustandsdiagrammen eines Stoffs; punkte und verlauf siehe design.zustandsdiagramm"""
    achsen = {"T-s": ("s", "T"), "h-s": ("s", "h"), "log p-h": ("h", "p")}
    linie, linien = saettigungslinie(name), isolinien(name)
    design.diagrammkarte(titel, {
        ansicht: lambda x=achsen[ansicht][0], y=achsen[ansicht][1]:
            design.zustandsdiagramm(linie, linien, punkte, x, y, verlauf) for ansicht in ansichten}, key)
    st.caption("Ein Klick in der Legende blendet eine Linienart aus oder ein. Mit der Maus einen Bereich aufziehen "
               "vergrößert ihn, ein Doppelklick setzt den Ausschnitt zurück.")


def hinweise(name):
    """Hinweise zu Nullpunkt, Druck und Gemischen unter den Ergebnissen"""
    stoff = STOFFE[name]
    st.caption(f"Nullpunkt für {name}: {stoff.nullpunkt}. Enthalpie, Entropie und innere Energie hängen vom "
               "Nullpunkt ab. Vergleiche zwischen verschiedenen Quellen deshalb nur Differenzen.")
    if stoff.art != stoffdaten.REIN:
        text = f"{name} ist ein Gemisch: Bei gleichem Druck liegen Siede- und Taupunkt auseinander (Temperaturgleit)."
        if stoff.art == stoffdaten.GEMISCH:
            text += (" CoolProp berechnet es aus seinen Bestandteilen. Nahe dem kritischen Punkt gibt es teils keine "
                     "Lösung, und das Diagramm zeigt nur Druck-, Temperatur- und Dampfgehaltslinien.")
        st.caption(text)
    st.caption("Überdruck ist auf 1,01325 bar bezogen. Ergebnisse, Diagramm und Tabelle verwenden immer den absoluten "
               "Druck. „–“ bedeutet: für diesen Zustand nicht definiert oder in CoolProp nicht verfügbar.")
    st.caption("Berechnet mit [CoolProp](http://www.coolprop.org/), Diagrammlinien mit "
               "[fluprodia](https://github.com/fwitte/fluprodia)")
