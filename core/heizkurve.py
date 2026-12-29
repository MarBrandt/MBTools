"""Heizkurve: Vor- und Rücklauftemperatur in Abhängigkeit von der Außentemperatur, Temperaturen in °C."""
from collections import namedtuple

import numpy as np
import pandas as pd

# Heizkörperexponenten n (Richtwerte, genauer Wert im Datenblatt)
HEIZFLAECHEN = {
    "Fußbodenheizung": 1.1,
    "Plattenheizkörper": 1.3,
    "Radiatoren": 1.3,
    "Konvektoren": 1.4,
    "Rohre, Rippenrohre": 1.25,
}

# vorlauf, ruecklauf: Auslegung bei Norm-Außentemperatur; k: Steilheitskorrektur; verschiebung in K;
# maximum: höchste Vorlauftemperatur
Auslegung = namedtuple("Auslegung", "vorlauf ruecklauf norm_aussen raum heizgrenze n k verschiebung maximum")


def fehler(a):
    """Erste unplausible Eingabe als Text oder None"""
    if a.vorlauf <= a.ruecklauf:
        return "Die Vorlauftemperatur muss über der Rücklauftemperatur liegen."
    if a.ruecklauf <= a.raum:
        return "Die Rücklauftemperatur muss über der Raumtemperatur liegen."
    if a.heizgrenze > a.raum:
        return "Die Heizgrenze darf nicht über der Raumtemperatur liegen."
    if a.norm_aussen >= a.heizgrenze:
        return "Die Norm-Außentemperatur muss unter der Heizgrenze liegen."
    if a.maximum <= a.raum:
        return "Die Obergrenze des Vorlaufs muss über der Raumtemperatur liegen."
    return None


def _mittel(a, last):
    """Mittlere Heizkörpertemperatur, die für den Heizlastanteil nötig ist"""
    uebertemperatur = (a.vorlauf + a.ruecklauf) / 2 - a.raum
    return a.raum + a.k * uebertemperatur * last ** (1 / a.n) + a.verschiebung


def _vorlauf(a, last):
    return _mittel(a, last) + (a.vorlauf - a.ruecklauf) / 2 * last


def steilheit(a):
    """Steilheit C1 in K^(1−1/n): mittlere Übertemperatur = C1 · (Raum − Außen)^(1/n)"""
    return a.k * ((a.vorlauf + a.ruecklauf) / 2 - a.raum) / (a.raum - a.norm_aussen) ** (1 / a.n)


def groesste_last(a):
    """Heizlastanteil, bei dem die Heizkurve die Obergrenze des Vorlaufs erreicht"""
    unten, oben = 0.0, 10.0
    for _ in range(60):
        mitte = (unten + oben) / 2
        if _vorlauf(a, mitte) < a.maximum:
            unten = mitte
        else:
            oben = mitte
    return unten


def grenztemperatur(a):
    """Außentemperatur, unter der der Vorlauf nicht weiter steigt"""
    return a.raum - groesste_last(a) * (a.raum - a.norm_aussen)


def heizkurve(a, aussen):
    """Tabelle zu den Außentemperaturen; ab der Heizgrenze ist die Heizung aus (Last 0, Temperaturen leer).

    Oberhalb der Grenztemperatur gilt die Heizkurve mit einer Spreizung proportional zur Last. Darunter bleibt der
    Vorlauf auf der Obergrenze. Die Heizfläche gibt dann bei gleichem Massenstrom nur noch die Leistung ab,
    die zu diesem Vorlauf gehört, deshalb bleibt auch der Rücklauf konstant.
    """
    aussen = np.asarray(aussen, dtype=float)
    an = aussen < a.heizgrenze
    last = np.where(an, (a.raum - aussen) / (a.raum - a.norm_aussen), 0.0)
    abgabe = np.minimum(last, groesste_last(a))
    vorlauf = np.minimum(_vorlauf(a, abgabe), a.maximum)
    ruecklauf = vorlauf - (a.vorlauf - a.ruecklauf) * abgabe
    # bei negativer Parallelverschiebung nie unter die Raumtemperatur
    vorlauf, ruecklauf = np.maximum(vorlauf, a.raum), np.maximum(ruecklauf, a.raum)
    return pd.DataFrame({
        "Außentemperatur": aussen,
        "Heizlastanteil": last,
        "Wärmeabgabe": abgabe,
        "Vorlauf": np.where(an, vorlauf, np.nan),
        "Rücklauf": np.where(an, ruecklauf, np.nan),
        "Mittel": np.where(an, (vorlauf + ruecklauf) / 2, np.nan)})
