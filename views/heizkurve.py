"""Heizkurve eines Gebäudes: Vor- und Rücklauftemperatur über der Außentemperatur und als Stundenprofil."""
import numpy as np
import pandas as pd
import streamlit as st

from core import heizkurve
from core.heizkurve import HEIZFLAECHEN
from ui import common, design
from ui.design import zahl

SCHNELLWAHL = [(35, 28), (45, 35), (55, 45), (70, 55)]

EINSTELLHILFE = """
| Beobachtung | Abhilfe |
|---|---|
| Raum immer zu kalt | Parallelverschiebung erhöhen |
| Raum nur an kalten Tagen zu kalt | Steilheitskorrektur erhöhen |
| Raum nur in der Übergangszeit zu kalt | Parallelverschiebung erhöhen, Steilheitskorrektur senken |
| Raum nur in der Übergangszeit zu warm | Parallelverschiebung senken, Steilheitskorrektur erhöhen |
"""


def _auslegung_setzen(vorlauf, ruecklauf):
    st.session_state["eingabe_hk_vorlauf"] = float(vorlauf)
    st.session_state["eingabe_hk_ruecklauf"] = float(ruecklauf)


def _exponent_setzen():
    st.session_state["eingabe_hk_n"] = HEIZFLAECHEN[st.session_state["eingabe_hk_flaeche"]]


def _temperatur(element, titel, key, vorgabe, **optionen):
    return element.number_input(titel, step=1.0, format="%.1f", key=design.eingabe(f"hk_{key}", vorgabe), **optionen)


def _eingaben():
    with design.karte("hk_auslegung"):
        st.subheader("Auslegung")
        with st.container(horizontal=True, gap="small"):
            for vl, rl in SCHNELLWAHL:
                st.button(f"{vl}/{rl}", key=f"hk_wahl_{vl}", on_click=_auslegung_setzen, args=(vl, rl))
        links, rechts = st.columns(2)
        vorlauf = _temperatur(links, "Vorlauf in °C", "vorlauf", 45.0)
        ruecklauf = _temperatur(rechts, "Rücklauf in °C", "ruecklauf", 35.0)
        norm_aussen = _temperatur(st, "Norm-Außentemperatur in °C", "norm", -11.0,
                                  help="Bis zu dieser Außentemperatur muss die Heizlast voll gedeckt sein. "
                                       "Den Wert je Postleitzahl legt die DIN/TS 12831-1 fest.")
        links, rechts = st.columns(2)
        raum = _temperatur(links, "Raum in °C", "raum", 20.0)
        heizgrenze = _temperatur(rechts, "Heizgrenze in °C", "heizgrenze", 15.0,
                                 help="Ab dieser Außentemperatur ist die Heizung aus.")

    with design.karte("hk_heizflaeche"):
        st.subheader("Heizfläche")
        st.selectbox("Art", list(HEIZFLAECHEN), key=design.eingabe("hk_flaeche", "Plattenheizkörper"),
                     on_change=_exponent_setzen)
        n = st.number_input("Heizkörperexponent n", min_value=1.0, max_value=2.0, step=0.01, format="%.2f",
                            key=design.eingabe("hk_n", HEIZFLAECHEN["Plattenheizkörper"]),
                            help="Richtwert zur gewählten Art. Den genauen Wert nennt das Datenblatt.")
        with st.expander("Feinabstimmung und Obergrenze"):
            k = st.number_input("Steilheitskorrektur", min_value=0.5, max_value=1.5, step=0.05, format="%.2f",
                                key=design.eingabe("hk_k", 1.0),
                                help="Bei 1 liegt die Kurve genau auf dem Auslegungspunkt. Üblich: 0,8 bis 1,2")
            verschiebung = st.number_input("Parallelverschiebung in K", min_value=-10.0, max_value=10.0, step=0.5,
                                           format="%.1f", key=design.eingabe("hk_verschiebung", 0.0))
            maximum = vorlauf
            if st.toggle("Eigene Obergrenze", key=design.eingabe("hk_begrenzt", False),
                         help="Ohne eigene Obergrenze steigt der Vorlauf höchstens bis zum Auslegungswert."):
                maximum = _temperatur(st, "Obergrenze in °C", "maximum", 45.0)
    return heizkurve.Auslegung(vorlauf, ruecklauf, norm_aussen, raum, heizgrenze, n, k, verschiebung, maximum)


def _hinweis_begrenzung(a):
    """Meldet, wenn der Vorlauf schon oberhalb der Norm-Außentemperatur an die Obergrenze stößt"""
    grenze = heizkurve.grenztemperatur(a)
    if grenze <= a.norm_aussen + 0.05:
        return
    if grenze >= a.heizgrenze:
        beginn = "Im gesamten Heizbetrieb"
    else:
        beginn = f"Unter {zahl(grenze, '°C', 1)} Außentemperatur"
    if a.maximum < a.vorlauf:
        st.warning(f"{beginn} reicht der auf {zahl(a.maximum, '°C', 1)} begrenzte Vorlauf nicht aus. Bei "
                   f"Norm-Außentemperatur werden nur {zahl(100 * heizkurve.groesste_last(a), '%', 0)} der Heizlast "
                   "gedeckt.")
    else:
        st.info(f"{beginn} liegt der Vorlauf an der Obergrenze von {zahl(a.maximum, '°C', 1)}, dort wirkt die "
                "Feinabstimmung nicht mehr. Bei Bedarf eine höhere eigene Obergrenze wählen.")


def _kurve_zeigen(a):
    with design.karte("hk_betriebspunkt"):
        aussen = st.slider("Außentemperatur am Betriebspunkt in °C", min_value=-25.0, max_value=25.0, step=0.5,
                           format="%.1f", key=design.eingabe("hk_aussen", 0.0))
    punkt = heizkurve.heizkurve(a, [aussen])
    z = punkt.iloc[0]
    if aussen >= a.heizgrenze:
        design.kennzahlen(("Status", "Heizung aus", ""), ("Heizlastanteil", 0.0, "%"))
    else:
        design.kennzahlen(("Vorlauf", zahl(z["Vorlauf"], "°C", 1), ""),
                          ("Rücklauf", zahl(z["Rücklauf"], "°C", 1), ""),
                          ("Spreizung", zahl(z["Vorlauf"] - z["Rücklauf"], "K", 1), ""),
                          ("Heizlastanteil", zahl(100 * z["Heizlastanteil"], "%", 0), ""))
    _hinweis_begrenzung(a)

    # bis knapp unter die Heizgrenze, denn dort endet die Kurve
    stellen = np.append(np.arange(min(a.norm_aussen - 5, aussen), a.heizgrenze - 0.05, 0.1), a.heizgrenze - 1e-6)
    # Heizflächen mit gleichem Exponenten haben dieselbe Kurve
    gleiche = {}
    for name, n in HEIZFLAECHEN.items():
        gleiche[n] = f"{gleiche[n]}, {name}" if n in gleiche else name
    design.diagrammkarte("Heizkurve", {
        "Heizkurve": lambda: design.bild_heizkurve(heizkurve.heizkurve(a, stellen), punkt, a.norm_aussen,
                                                   a.heizgrenze),
        "Heizflächen im Vergleich": lambda: design.bild_heizflaechen(
            {f"{name} (n = {zahl(n)})": heizkurve.heizkurve(a._replace(n=n), stellen)
             for n, name in gleiche.items()}, a.norm_aussen, a.heizgrenze)}, key="heizkurve")

    # ganze Grade; die Heizgrenze selbst zählt schon als „aus“
    grad = np.arange(np.floor(a.norm_aussen) - 5, a.heizgrenze)
    common.download("Heizkurve herunterladen", _export(heizkurve.heizkurve(a, grad)), "Heizkurve.xlsx",
                    key="dl_heizkurve")


def _export(df):
    return pd.DataFrame({"Außentemperatur in °C": df["Außentemperatur"], "Vorlauf in °C": df["Vorlauf"],
                         "Rücklauf in °C": df["Rücklauf"], "Heizlastanteil in %": 100 * df["Heizlastanteil"],
                         "Gedeckte Last in % der Auslegung": 100 * df["Wärmeabgabe"]})


def _stundenprofil(a):
    st.subheader("Stundenprofil")
    ort = common.ort_oder_hinweis()
    weather = common.wetter_laden(ort)
    if weather is None:
        return
    df = heizkurve.heizkurve(a, weather["temperature_2m"])
    df.index = weather.index
    an = df["Vorlauf"].notna()
    gewicht = df["Wärmeabgabe"].sum()
    mittel = (df["Vorlauf"] * df["Wärmeabgabe"]).sum() / gewicht if gewicht else np.nan
    design.kennzahlen(("Heizstunden", zahl(an.sum(), "h", 0), ""),
                      ("Höchster Vorlauf", zahl(df["Vorlauf"].max(), "°C", 1), ""),
                      ("Mittlerer Vorlauf, nach Last gewichtet", zahl(mittel, "°C", 1), ""),
                      ("Stunden unter Norm-Außentemperatur",
                       zahl((df["Außentemperatur"] < a.norm_aussen).sum(), "h", 0), ""))
    design.diagrammkarte(f"Vor- und Rücklauf in {ort.stadt} {ort.jahr}", {
        "Vorlauf": lambda: design.bild_verlauf(df["Vorlauf"], "Vorlauf", "°C", design.WAERME),
        "Rücklauf": lambda: design.bild_verlauf(df["Rücklauf"], "Rücklauf", "°C", design.BLAU),
        "Jahresbild Vorlauf": lambda: design.bild_jahr(df["Vorlauf"], "°C", design.WAERME)}, key="hk_stunden")
    export = _export(df)
    export.insert(0, "Datum (UTC)", df.index)
    common.download("Stundenprofil herunterladen", export, f"Heizkurve_{ort.stadt}_{ort.jahr}.xlsx",
                    key="dl_hk_stunden")
    st.caption("Gerechnet mit der Außentemperatur jeder einzelnen Stunde. Reale Regler mitteln sie meist über mehrere "
               "Stunden. In Stunden ab der Heizgrenze ist die Heizung aus und die Temperaturen bleiben leer.")


def _erklaerung(a, gueltig):
    with design.karte("hk_prinzip"):
        st.subheader("Prinzip")
        st.markdown("Je kälter es draußen ist, desto mehr Wärme verliert das Gebäude und desto wärmer muss das "
                    "Heizwasser sein. Die Heizkurve ordnet jeder Außentemperatur die passende Vorlauftemperatur zu. "
                    "Sie ist leicht gekrümmt, weil Heizflächen bei höherer Temperatur überproportional mehr Wärme "
                    "abgeben.")
        st.markdown("**1. Heizlastanteil:** Wie viel der Auslegungsleistung wird gebraucht?")
        st.latex(r"\varphi = \frac{T_R - T_U}{T_R - T_{NA}}")
        st.markdown("**2. Mittlere Heizkörpertemperatur**, bei der die Heizfläche diese Leistung abgibt:")
        st.latex(r"T_H = T_R + k \cdot \left(\frac{T_{VL,A} + T_{RL,A}}{2} - T_R\right) \cdot \varphi^{1/n} + C_2")
        st.markdown("**3. Vor- und Rücklauf** liegen je eine halbe Spreizung darüber und darunter. Bei konstantem "
                    "Massenstrom ist die Spreizung proportional zur Leistung:")
        st.latex(r"T_{VL} = T_H + \frac{T_{VL,A} - T_{RL,A}}{2} \cdot \varphi \qquad "
                 r"T_{RL} = T_{VL} - (T_{VL,A} - T_{RL,A}) \cdot \varphi")
        st.markdown("**4. Obergrenze:** Erreicht der Vorlauf die Obergrenze, bleiben Vor- und Rücklauf konstant. "
                    "Ohne eigene Obergrenze ist das bei der Norm-Außentemperatur der Fall.")
    with design.karte("hk_parameter"):
        st.subheader("Parameter")
        steilheit = zahl(heizkurve.steilheit(a), "", 3) if gueltig else "–"
        st.markdown(f"""
| Parameter | Zeichen | Aktuell | Bedeutung |
|---|---|---|---|
| Vorlauf, Rücklauf | $T_{{VL,A}}$, $T_{{RL,A}}$ | {zahl(a.vorlauf, "", 1)} / {zahl(a.ruecklauf, "°C", 1)} | Temperaturen bei Norm-Außentemperatur |
| Norm-Außentemperatur | $T_{{NA}}$ | {zahl(a.norm_aussen, "°C", 1)} | Bis hier soll die Heizlast voll gedeckt sein |
| Raumtemperatur | $T_R$ | {zahl(a.raum, "°C", 1)} | Gewünschte Temperatur im Raum |
| Außentemperatur | $T_U$ | – | Am Betriebspunkt oder je Stunde |
| Heizgrenze | $T_G$ | {zahl(a.heizgrenze, "°C", 1)} | Ab hier ist die Heizung aus |
| Heizkörperexponent | $n$ | {zahl(a.n)} | Krümmung der Kurve, je nach Heizfläche |
| Steilheitskorrektur | $k$ | {zahl(a.k)} | Wirkt an kalten Tagen am stärksten |
| Parallelverschiebung | $C_2$ | {zahl(a.verschiebung, "K", 1)} | Hebt oder senkt die ganze Kurve |
| Obergrenze | $T_{{VL,max}}$ | {zahl(a.maximum, "°C", 1)} | Höchster Vorlauf |
| Steilheit | $C_1$ | {steilheit} | Ergibt sich aus der Auslegung, nur Anzeige |
""")
    if gueltig:
        # ohne Obergrenze, damit die Wirkung bis zur Norm-Außentemperatur sichtbar ist
        frei = a._replace(k=1.0, verschiebung=0.0, maximum=1000.0)
        stellen = np.linspace(a.norm_aussen, a.heizgrenze - 1e-6, 200)

        def bild(feld, name, werte, einheit=""):
            return design.bild_heizflaechen(
                {f"{name} {zahl(w, einheit)}": heizkurve.heizkurve(frei._replace(**{feld: w}), stellen)
                 for w in werte}, a.norm_aussen, a.heizgrenze)

        design.diagrammkarte("Wirkung der Parameter", {
            "Steilheit k": lambda: bild("k", "k =", (0.8, 1.0, 1.2)),
            "Verschiebung C₂": lambda: bild("verschiebung", "C₂ =", (-3.0, 0.0, 3.0), "K"),
            "Exponent n": lambda: bild("n", "n =", (1.0, 1.3, 1.6))}, key="hk_wirkung")
    with design.karte("hk_einstellhilfe"):
        st.subheader("Einstellhilfe")
        st.markdown(EINSTELLHILFE)


def app():
    design.seitenkopf("Heizkurve",
                      "Vor- und Rücklauftemperatur eines Gebäudes in Abhängigkeit von Außentemperatur und Heizfläche.",
                      "wetter")
    berechnung, erklaerung = st.tabs([design.reiter("Heizkurve", "wetter"), ":material/info: Erklärung"])
    with berechnung:
        links, rechts = st.columns([1, 2])
        with links:
            a = _eingaben()
    meldung = heizkurve.fehler(a)
    # vor der Berechnung, denn die endet bei falschen Eingaben oder ohne Ort vorzeitig
    with erklaerung:
        _erklaerung(a, meldung is None)
    with berechnung:
        with rechts:
            if meldung:
                st.error(meldung)
                st.stop()
            _kurve_zeigen(a)
        _stundenprofil(a)
