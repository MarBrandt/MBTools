"""Auslegung und Nachrechnung von Wärmeübertragern mit Temperaturverlauf."""
import math

import numpy as np
import pandas as pd
import streamlit as st

from core import waermeuebertrager as wt
from core.waermeuebertrager import GEGENSTROM, GLEICHSTROM, KONDENSATOR, KREUZSTROM, STROMFUEHRUNGEN, VERDAMPFER
from ui import common, design
from ui.design import geltend, zahl

EIGENER_WERT = "Eigener Wert"
AUSLEGUNG, NACHRECHNUNG = "Auslegung", "Nachrechnung"

BAUARTEN = {
    GEGENSTROM: "Beide Fluide strömen gegeneinander. Kleinste Fläche.",
    GLEICHSTROM: "Beide Fluide strömen in dieselbe Richtung. Größte Fläche.",
    KREUZSTROM: "Die Fluide strömen quer zueinander und vermischen sich nicht in sich (reiner Kreuzstrom).",
    KONDENSATOR: "Das warme Fluid kondensiert bei konstanter Temperatur.",
    VERDAMPFER: "Das kalte Fluid verdampft bei konstanter Temperatur.",
}

# Vorgaben je Fall: Eintritt warm und kalt in °C, Massenströme in kg/s, Austritt warm und kalt in °C, Wärmestrom in kW
NORMAL = ""
VORGABEN = {
    NORMAL: dict(t1=80.0, t2=40.0, m1=1.0, m2=1.2, aus1=55.0, aus2=60.0, q=100.0),
    KONDENSATOR: dict(t1=100.0, t2=10.0, m2=0.5, aus2=80.0, q=140.0, hfg=2256.5),
    VERDAMPFER: dict(t1=12.0, t2=2.0, m1=1.0, aus1=6.0, q=25.0, hfg=372.0),
}


def _feld(titel, key, vorgabe, element=st, schritt=1.0, format="%.1f", minimum=None, **optionen):
    return element.number_input(titel, step=schritt, format=format, min_value=minimum,
                                key=design.eingabe(f"wt_{key}", vorgabe), **optionen)


# %% Eingaben

def _fluid(nummer, fall, vorgabe, t_mittel):
    """Massenstrom und Wärmekapazität; Ergebnis: Wärmekapazitätsstrom in kW/K"""
    m = _feld("Massenstrom in kg/s", f"m{nummer}{fall}", vorgabe[f"m{nummer}"], schritt=0.1, format="%.3f",
              minimum=0.001)
    fluid = st.selectbox("Fluid", [*wt.FLUIDE, EIGENER_WERT], key=design.eingabe(f"wt_fluid{nummer}{fall}", "Wasser"))
    if fluid == EIGENER_WERT:
        cp = _feld("Wärmekapazität in kJ/(kg·K)", f"cp{nummer}{fall}", 4.18, schritt=0.01, format="%.3f",
                   minimum=0.001)
    else:
        cp = wt.waermekapazitaet(fluid, t_mittel)
        if cp is None:
            st.error(f"Für {fluid} gibt es bei {zahl(t_mittel, '°C', 1)} keine Stoffdaten. Wähle „{EIGENER_WERT}“.")
            return None
        st.caption(f"Wärmekapazität {zahl(cp, 'kJ/(kg·K)')} bei {zahl(t_mittel, '°C', 1)}")
    return m * cp


def _phasenwechsel(fall, vorgabe):
    return _feld("Verdampfungsenthalpie in kJ/kg", f"hfg{fall}", vorgabe["hfg"], schritt=10.0, minimum=1.0,
                 help="Nur für den Massenstrom. Vorgabe: " + (
                     "Wasser bei 100 °C" if fall == KONDENSATOR else "Propan (R290) bei 2 °C")
                 + ". Andere Werte findest du unter „Stoffdaten und Kreisprozesse“.")


def _waermedurchgang():
    """k in W/(m²·K) und Innendurchmesser des Rohrs in m oder None"""
    durchmesser = None
    if not st.toggle("k berechnen", key=design.eingabe("wt_k_rechnen", False),
                     help="Aus Wärmeübergang, Wand und Verschmutzung"):
        return _feld("Wärmedurchgangskoeffizient k in W/(m²·K)", "k", 1000.0, schritt=50.0, format="%.0f", minimum=1.0,
                     help="Hängt stark von Fluid, Strömung und Bauform ab. Genaue Werte nennt der Hersteller."), None
    wand = design.umschalter(st.segmented_control, "Trennwand", ["Platte", "Rohr"], "wt_wand")
    a_i = _feld("Wärmeübergang innen in W/(m²·K)", "alpha_i", 3000.0, schritt=100.0, format="%.0f", minimum=0.1)
    a_e = _feld("Wärmeübergang außen in W/(m²·K)", "alpha_e", 3000.0, schritt=100.0, format="%.0f", minimum=0.1)
    s = _feld("Wandstärke in mm", "wandstaerke", 0.5, schritt=0.1, format="%.2f", minimum=0.01) / 1000
    leitfaehigkeit = _feld("Wärmeleitfähigkeit der Wand in W/(m·K)", "lambda", 15.0, minimum=0.01,
                           help="Edelstahl etwa 15, Stahl etwa 50, Kupfer etwa 380")
    hilfe = ("Anhaltswerte in 10⁻³ m²·K/W: destilliertes Wasser 0,1; Flusswasser 0,2 bis 1,0; Kältemittel 0,2; "
             "Druckluft 0,35; Abgase 1,8")
    f_i = _feld("Verschmutzung innen in 10⁻³ m²·K/W", "fouling_i", 0.0, schritt=0.05, format="%.2f", minimum=0.0,
                help=hilfe) / 1000
    f_e = _feld("Verschmutzung außen in 10⁻³ m²·K/W", "fouling_e", 0.0, schritt=0.05, format="%.2f", minimum=0.0,
                help=hilfe) / 1000
    if wand == "Platte":
        k = wt.k_platte(a_i, a_e, s, leitfaehigkeit, f_i, f_e)
    else:
        durchmesser = _feld("Innendurchmesser in mm", "durchmesser", 15.0, minimum=0.1) / 1000
        k = wt.k_rohr(a_i, a_e, s, leitfaehigkeit, durchmesser, f_i, f_e)
    st.markdown(f"**k = {zahl(k, 'W/(m²·K)', 0)}**" + (", bezogen auf die Innenfläche" if durchmesser else ""))
    return k, durchmesser


def _eingaben():
    """Alle Eingaben als dict oder None, wenn eine Angabe fehlt"""
    with design.karte("wt_aufgabe"):
        st.subheader("Aufgabe")
        aufgabe = design.umschalter(st.segmented_control, "Rechenrichtung", [AUSLEGUNG, NACHRECHNUNG], "wt_aufgabe",
                                    help="Auslegung: Ziel vorgeben, Fläche berechnen. "
                                         "Nachrechnung: Fläche vorgeben, Austrittstemperaturen berechnen.")
        art = st.selectbox("Bauart", list(BAUARTEN), key=design.eingabe("wt_art", GEGENSTROM))
        st.caption(BAUARTEN[art])
    fall = art if art in (KONDENSATOR, VERDAMPFER) else NORMAL
    vorgabe = VORGABEN[fall]
    hfg = None

    warm, kalt = design.karte("wt_warm"), design.karte("wt_kalt")
    with warm:
        st.subheader("Warmes Fluid")
        t1 = _feld("Kondensationstemperatur in °C" if fall == KONDENSATOR else "Eintritt in °C", f"t1{fall}",
                   vorgabe["t1"])
    with kalt:
        st.subheader("Kaltes Fluid")
        t2 = _feld("Verdampfungstemperatur in °C" if fall == VERDAMPFER else "Eintritt in °C", f"t2{fall}",
                   vorgabe["t2"])
    with warm:
        if fall == KONDENSATOR:
            w1, hfg = math.inf, _phasenwechsel(fall, vorgabe)
        else:
            w1 = _fluid(1, fall, vorgabe, (t1 + t2) / 2)
    with kalt:
        if fall == VERDAMPFER:
            w2, hfg = math.inf, _phasenwechsel(fall, vorgabe)
        else:
            w2 = _fluid(2, fall, vorgabe, (t1 + t2) / 2)

    ziel = wert = flaeche = None
    if aufgabe == AUSLEGUNG:
        with design.karte("wt_ziel"):
            st.subheader("Ziel")
            ziele = {"Austritt kalt": "aus2", "Austritt warm": "aus1", "Wärmestrom": "q"}
            ziele = {name: key for name, key in ziele.items() if key in vorgabe}
            ziel = ziele[design.umschalter(st.segmented_control, "Vorgabe", list(ziele), f"wt_ziel{fall}")]
            if ziel == "q":
                wert = _feld("Wärmestrom in kW", f"q{fall}", vorgabe["q"], schritt=10.0, minimum=0.001)
            else:
                wert = _feld("Austritt in °C", f"{ziel}{fall}", vorgabe[ziel])
    with design.karte("wt_flaeche"):
        st.subheader("Wärmedurchgang")
        if aufgabe == NACHRECHNUNG:
            flaeche = _feld("Übertragungsfläche in m²", "flaeche", 5.0, schritt=0.5, format="%.2f", minimum=0.01)
        k, durchmesser = _waermedurchgang()
    if w1 is None or w2 is None:
        return None
    return dict(art=art, fall=fall, t1=t1, t2=t2, w1=w1, w2=w2, hfg=hfg, ziel=ziel, wert=wert, k=k,
                flaeche=flaeche, durchmesser=durchmesser)


# %% Ergebnisse

def _waermestrom(e):
    """Gesuchter Wärmestrom aus dem Ziel"""
    return {"aus1": lambda: e["w1"] * (e["t1"] - e["wert"]), "aus2": lambda: e["w2"] * (e["wert"] - e["t2"]),
            "q": lambda: e["wert"]}[e["ziel"]]()


def _rechnen(e, art):
    strom = (art, e["t1"], e["t2"], e["w1"], e["w2"])
    if e["ziel"]:
        return wt.auslegen(*strom, _waermestrom(e))
    return wt.nachrechnen(*strom, e["k"] * e["flaeche"] / 1000)


def _fehler(e):
    if e["t1"] <= e["t2"]:
        return "Das warme Fluid muss wärmer sein als das kalte."
    if e["ziel"] == "aus1" and e["wert"] >= e["t1"]:
        return "Das warme Fluid muss kälter austreten, als es eintritt."
    if e["ziel"] == "aus2" and e["wert"] <= e["t2"]:
        return "Das kalte Fluid muss wärmer austreten, als es eintritt."
    return None


def _nicht_erreichbar(e, grenze):
    text = f"Mit {e['art']} ist dieses Ziel nicht erreichbar, auch nicht mit einer sehr großen Fläche. "
    text += f"Höchstens möglich sind {geltend(grenze, 'kW', 4)}"
    if e["ziel"] == "aus1":
        text += f", also {zahl(e['t1'] - grenze / e['w1'], '°C', 1)} am Austritt des warmen Fluids"
    if e["ziel"] == "aus2":
        text += f", also {zahl(e['t2'] + grenze / e['w2'], '°C', 1)} am Austritt des kalten Fluids"
    return text + "."


def _verlauf(e, art, erg):
    return wt.verlauf(art, e["t1"], e["t2"], e["w1"], e["w2"], erg)


def _diagramm(e, erg):
    """Diagramm und die Tabelle für den Download"""
    art = e["art"]
    if art == KREUZSTROM:
        feld1, feld2, aus1, aus2 = wt.kreuzstromfeld(e["t1"], e["t2"], e["w1"], e["w2"], erg.ka)
        design.diagrammkarte("Temperaturkarte", {"Karte": lambda: design.bild_kreuzstrom(
            feld1, feld2, e["t2"], e["t1"])}, key="wt_kreuz")
        st.caption(f"Am Austritt ist die Temperatur nicht überall gleich: warmes Fluid {zahl(aus1.min(), '', 1)} bis "
                   f"{zahl(aus1.max(), '°C', 1)}, kaltes Fluid {zahl(aus2.min(), '', 1)} bis "
                   f"{zahl(aus2.max(), '°C', 1)}. Die Kennzahlen oben gelten nach dem Vermischen.")
        return pd.DataFrame({"Stelle quer zur Strömung in %": (np.arange(len(aus1)) + 0.5) / len(aus1) * 100,
                             "Austritt warmes Fluid in °C": aus1, "Austritt kaltes Fluid in °C": aus2})
    x, warm, kalt = _verlauf(e, art, erg)
    ansichten = {"Verlauf": lambda: design.bild_waermeuebertrager([("", x, warm, kalt, art == GEGENSTROM)])}
    if e["fall"] == NORMAL:
        def vergleich():
            andere = GLEICHSTROM if art == GEGENSTROM else GEGENSTROM
            vergleichswert = wt.nachrechnen(andere, e["t1"], e["t2"], e["w1"], e["w2"], erg.ka)
            return design.bild_waermeuebertrager([
                (f", {art}", x, warm, kalt, art == GEGENSTROM),
                (f", {andere}", *_verlauf(e, andere, vergleichswert), andere == GEGENSTROM)])
        ansichten["Gleich- und Gegenstrom"] = vergleich
    design.diagrammkarte("Temperaturverlauf", ansichten, key=f"wt_{'normal' if len(ansichten) > 1 else 'phase'}")
    if st.session_state.get("eingabe_ansicht_wt_normal") == "Gleich- und Gegenstrom" and len(ansichten) > 1:
        st.caption("Der Vergleich zeigt beide Stromführungen mit derselben Fläche.")
    return pd.DataFrame({"Anteil der Fläche in %": x * 100, "Warmes Fluid in °C": warm, "Kaltes Fluid in °C": kalt,
                         "Temperaturdifferenz in K": warm - kalt})


def _bauarten_vergleich(e):
    zeilen = []
    for art in STROMFUEHRUNGEN:
        try:
            erg = _rechnen(e, art)
        except wt.NichtErreichbar:
            erg = None
        zeile = {"Bauart": art}
        if e["ziel"]:
            zeile["Nötige Fläche in m²"] = 1000 * erg.ka / e["k"] if erg else np.nan
        zeile["Wärmestrom in kW"] = erg.q if erg else np.nan
        zeile["Austritt warm in °C"] = erg.t1_aus if erg else np.nan
        zeile["Austritt kalt in °C"] = erg.t2_aus if erg else np.nan
        zeilen.append(zeile)
    with design.karte("wt_vergleich"):
        st.subheader("Bauarten im Vergleich")
        design.tabelle(pd.DataFrame(zeilen), ziffern=4)
        st.caption("„–“ bedeutet: mit dieser Bauart nicht erreichbar." if e["ziel"]
                   else "Alle Bauarten mit derselben Fläche und demselben k.")


def _ergebnisse(e):
    meldung = _fehler(e)
    if meldung:
        st.error(meldung)
        return
    try:
        erg = _rechnen(e, e["art"])
    except wt.NichtErreichbar as grenze:
        st.warning(_nicht_erreichbar(e, grenze.args[0]))
        if e["fall"] == NORMAL:
            _bauarten_vergleich(e)
        return
    flaeche = 1000 * erg.ka / e["k"]
    design.kennzahlen(("Wärmestrom", geltend(erg.q, "kW", 4), ""),
                      ("Fläche", geltend(flaeche, "m²", 3), ""),
                      ("Wirkungsgrad", zahl(100 * erg.wirkungsgrad, "%", 0), ""))
    design.kennzahlen(("Austritt warm", zahl(erg.t1_aus, "°C", 1), ""),
                      ("Austritt kalt", zahl(erg.t2_aus, "°C", 1), ""),
                      ("Mittlere ΔT", zahl(erg.dt_mittel, "K", 1), ""))
    st.caption(f"Übertragungsfähigkeit k · A = {geltend(erg.ka, 'kW/K', 3)}, NTU = {zahl(erg.ntu)}")
    if e["durchmesser"]:
        st.caption(f"Nötige Rohrlänge insgesamt: {geltend(flaeche / math.pi / e['durchmesser'], 'm', 4)}, "
                   "in der Praxis auf viele parallele Rohre verteilt.")
    if e["hfg"]:
        st.caption(f"{'Kondensierter' if e['fall'] == KONDENSATOR else 'Verdampfter'} Massenstrom: "
                   f"{geltend(erg.q / e['hfg'], 'kg/s', 3)}")
    tabelle = _diagramm(e, erg)
    common.download("Verlauf herunterladen", tabelle, f"Waermeuebertrager_{e['art']}.xlsx", key="dl_wt")
    if e["fall"] == NORMAL:
        _bauarten_vergleich(e)


# %% Erklärung

def _erklaerung():
    with design.karte("wt_prinzip"):
        st.subheader("Prinzip")
        st.markdown(
            "In einem Wärmeübertrager gibt ein warmes Fluid (1) Wärme durch eine Wand an ein kaltes Fluid (2) ab. "
            "Ein Strich steht für den Eintritt, zwei Striche für den Austritt.\n\n"
            "**1. Energiebilanz:** Was das warme Fluid abgibt, nimmt das kalte auf. Der Wärmekapazitätsstrom "
            "sagt, wie viel Wärme ein Fluid je Kelvin transportiert.")
        st.latex(r"\dot W = \dot m \cdot c_p \qquad \dot Q = \dot W_1 \cdot (\vartheta_1' - \vartheta_1'') "
                 r"= \dot W_2 \cdot (\vartheta_2'' - \vartheta_2')")
        st.markdown("**2. Wärmedurchgang:** Je größer Fläche, k-Wert und Temperaturunterschied, desto mehr Wärme "
                    "fließt. Weil sich der Unterschied entlang der Fläche ändert, wird er logarithmisch gemittelt. "
                    "Beim Kreuzstrom gilt statt der Formel der aus der Reihe von Nußelt berechnete Mittelwert.")
        st.latex(r"\dot Q = k \cdot A \cdot \Delta\vartheta_{m} \qquad \Delta\vartheta_{log} = "
                 r"\frac{\Delta\vartheta_0 - \Delta\vartheta_L}{\ln(\Delta\vartheta_0 / \Delta\vartheta_L)}")
        st.markdown(r"$\Delta\vartheta_0$ und $\Delta\vartheta_L$ sind die Temperaturunterschiede an den beiden Enden des Wärmeübertragers.")
        st.markdown("**3. Kennzahlen:** NTU beschreibt die Größe des Wärmeübertragers im Verhältnis zum Stoffstrom. "
                    "Der Wärmewirkungsgrad vergleicht den Wärmestrom mit dem größtmöglichen, der "
                    "bei unendlich großer Fläche im Gegenstrom flösse. NTU bezieht sich hier auf den kleineren "
                    "Wärmekapazitätsstrom.")
        st.latex(r"NTU = \frac{k \cdot A}{\dot W_{min}} \qquad \varepsilon = "
                 r"\frac{\dot Q}{\dot W_{min} \cdot (\vartheta_1' - \vartheta_2')}")

    with design.karte("wt_verlauf"):
        st.subheader("Temperaturverlauf")
        st.markdown("Die Energiebilanz an einem schmalen Stück der Fläche zeigt: Beide Temperaturen ändern sich umso "
                    "schneller, je größer der örtliche Unterschied ist. Daraus folgt eine Exponentialfunktion. "
                    "x/L läuft von 0 bis 1 in Strömungsrichtung des warmen Fluids, "
                    "$NTU_1 = kA/\\dot W_1$ und $NTU_2 = kA/\\dot W_2$.")
        st.markdown("**Gleichstrom:** Die Temperaturen nähern sich einander an.")
        st.latex(r"\vartheta_1(x) = \vartheta_1' - \frac{NTU_1 \cdot (\vartheta_1' - \vartheta_2')}{NTU_1 + NTU_2} "
                 r"\cdot \left(1 - e^{-(NTU_1 + NTU_2) \cdot x/L}\right)")
        st.latex(r"\vartheta_2(x) = \vartheta_2' + \frac{NTU_2 \cdot (\vartheta_1' - \vartheta_2')}{NTU_1 + NTU_2} "
                 r"\cdot \left(1 - e^{-(NTU_1 + NTU_2) \cdot x/L}\right)")
        st.markdown("**Gegenstrom:** Das kalte Fluid tritt dort aus, wo das warme eintritt. In der Formel steht "
                    "deshalb die Differenz der NTU.")
        st.latex(r"\vartheta_1(x) = \vartheta_1' - \frac{NTU_1 \cdot (\vartheta_1' - \vartheta_2'')}{NTU_1 - NTU_2} "
                 r"\cdot \left(1 - e^{-(NTU_1 - NTU_2) \cdot x/L}\right)")
        st.latex(r"\vartheta_2(x) = \vartheta_2'' - \frac{NTU_2 \cdot (\vartheta_1' - \vartheta_2'')}{NTU_1 - NTU_2} "
                 r"\cdot \left(1 - e^{-(NTU_1 - NTU_2) \cdot x/L}\right)")
        st.markdown("Sind beide Wärmekapazitätsströme gleich, werden daraus zwei parallele Geraden.")
        st.markdown("**Kondensator und Verdampfer:** Die Temperatur des Fluids im Phasenwechsel bleibt konstant, die "
                    "Stromführung spielt keine Rolle. Es gelten die Formeln des Gleichstroms mit NTU = 0 für dieses "
                    "Fluid.")
        st.markdown("**Kreuzstrom:** Die Temperaturen hängen von zwei Richtungen ab. Die Seite teilt die Fläche in "
                    "60 × 60 Felder und bilanziert jedes einzeln, daher die Temperaturkarte statt einer Kurve.")

    with design.karte("wt_bauarten"):
        st.subheader("Bauarten")
        st.markdown("""
| Bauart | Eigenschaft | Typische Anwendung |
|---|---|---|
| Gegenstrom | Kleinste Fläche, das kalte Fluid kann wärmer austreten als das warme | Plattenwärmeübertrager, Fernwärme |
| Kreuzstrom | Liegt zwischen Gegen- und Gleichstrom | Luftkühler, Heizregister, Wärmerückgewinnung |
| Gleichstrom | Größte Fläche, das kalte Fluid bleibt immer kälter als das warme am Austritt | Wenn die Wandtemperatur begrenzt sein muss |
| Kondensator, Verdampfer | Eine Seite mit konstanter Temperatur | Dampf, Wärmepumpen, Kälteanlagen |
""")

    with design.karte("wt_parameter"):
        st.subheader("Parameter")
        st.markdown(r"""
| Parameter | Zeichen | Einheit | Bedeutung |
|---|---|---|---|
| Eintritt, Austritt | $\vartheta'$, $\vartheta''$ | °C | Temperaturen der Fluide |
| Wärmekapazitätsstrom | $\dot W$ | kW/K | Massenstrom mal Wärmekapazität |
| Wärmedurchgangskoeffizient | $k$ | W/(m²·K) | Wärmestrom je Fläche und Kelvin |
| Übertragungsfläche | $A$ | m² | Beim Rohr die Innenfläche |
| Übertragungsfähigkeit | $k \cdot A$ | kW/K | Größe des Wärmeübertragers |
| Wärmeübergang | $\alpha$ | W/(m²·K) | Vom Fluid an die Wand, innen (i) und außen (e) |
| Wandstärke, Leitfähigkeit | $s$, $\lambda$ | m, W/(m·K) | Widerstand der Wand |
| Verschmutzung | $R_f$ | m²·K/W | Zusätzlicher Widerstand durch Ablagerungen |
""")
        st.markdown("**k-Wert einer Platte und eines Rohrs** (bezogen auf die Innenfläche):")
        st.latex(r"\frac{1}{k} = \frac{1}{\alpha_i} + R_{f,i} + \frac{s}{\lambda} + R_{f,e} + \frac{1}{\alpha_e}")
        st.latex(r"\frac{1}{k} = \frac{1}{\alpha_i} + R_{f,i} + \frac{r_i}{\lambda} \ln\frac{r_e}{r_i} "
                 r"+ \frac{r_i}{r_e} \left(R_{f,e} + \frac{1}{\alpha_e}\right)")

    with design.karte("wt_annahmen"):
        st.subheader("Annahmen")
        st.markdown("""
- Der Betrieb ist stationär und nach außen geht keine Wärme verloren.
- k-Wert und Wärmekapazitäten sind überall gleich. Die Wärmekapazität gilt für das Mittel beider Eintrittstemperaturen.
- Beim Kondensieren und Verdampfen gibt es weder Überhitzung noch Unterkühlung.
- Druckverluste werden nicht berechnet.
""")
        st.caption("Grundlage: „Praxis der Wärmeübertragung“, Hanser Verlag, Kapitel 7")


def app():
    design.seitenkopf("Wärmeübertrager",
                      "Fläche oder Austrittstemperaturen berechnen und den Temperaturverlauf verschiedener Bauarten "
                      "vergleichen.", "waermeuebertrager")
    berechnung, erklaerung = st.tabs([design.reiter("Berechnung", "waermeuebertrager"), ":material/info: Erklärung"])
    with berechnung:
        links, rechts = st.columns([1, 2])
        with links:
            eingaben = _eingaben()
        with rechts:
            if eingaben:
                _ergebnisse(eingaben)
    with erklaerung:
        _erklaerung()
