"""Wärmeübertrager: Auslegung, Nachrechnung und Temperaturverläufe mit dimensionslosen Kennzahlen.

Temperaturen in °C, Wärmekapazitätsströme w und Übertragungsfähigkeit ka in kW/K, Wärmestrom in kW.
Fluid 1 gibt Wärme ab, Fluid 2 nimmt sie auf. Bei Kondensation oder Verdampfung ist w unendlich (math.inf).
Formeln nach „Praxis der Wärmeübertragung“ (Hanser), Kapitel 7.
"""
import math
from collections import namedtuple

import numpy as np
from CoolProp.CoolProp import PropsSI

GEGENSTROM, GLEICHSTROM, KREUZSTROM = "Gegenstrom", "Gleichstrom", "Kreuzstrom"
KONDENSATOR, VERDAMPFER = "Kondensator", "Verdampfer"
STROMFUEHRUNGEN = (GEGENSTROM, KREUZSTROM, GLEICHSTROM)

# Fluide für die Wärmekapazität: (Name in CoolProp, zweite Zustandsgröße neben der Temperatur)
FLUIDE = {
    "Wasser": ("Water", ("Q", 0)),
    "Wasser mit 30 % Ethylenglykol": ("INCOMP::MEG-30%", ("P", 3e5)),
    "Luft (trocken)": ("Air", ("P", 101325)),
}

NTU_MAX = 50    # darüber ändert sich praktisch nichts mehr

Ergebnis = namedtuple("Ergebnis", "q t1_aus t2_aus ka ntu wirkungsgrad dt_mittel")


class NichtErreichbar(Exception):
    """Die Aufgabe ist mit dieser Bauart nicht lösbar; der Text ist für die Oberfläche gedacht."""


def waermekapazitaet(fluid, temperatur):
    """cp in kJ/(kg·K) oder None außerhalb des gültigen Bereichs"""
    name, (groesse, wert) = FLUIDE[fluid]
    if name == "Water" and temperatur <= 0:     # CoolProp rechnet hier mit unterkühltem Wasser weiter
        return None
    try:
        return PropsSI("C", "T", temperatur + 273.15, groesse, wert, name) / 1000
    except ValueError:
        return None


# %% Wärmedurchgang, k in W/(m²·K)

def k_platte(alpha_innen, alpha_aussen, wand, leitfaehigkeit, fouling_innen=0.0, fouling_aussen=0.0):
    """wand in m, fouling in m²·K/W"""
    return 1 / (1 / alpha_innen + fouling_innen + wand / leitfaehigkeit + fouling_aussen + 1 / alpha_aussen)


def k_rohr(alpha_innen, alpha_aussen, wand, leitfaehigkeit, durchmesser_innen, fouling_innen=0.0, fouling_aussen=0.0):
    """Bezogen auf die Innenfläche. Widerstände der Außenseite zählen deshalb nur mit r_innen / r_außen."""
    r_i = durchmesser_innen / 2
    r_e = r_i + wand
    return 1 / (1 / alpha_innen + fouling_innen + r_i / leitfaehigkeit * math.log(r_e / r_i)
                + r_i / r_e * (fouling_aussen + 1 / alpha_aussen))


# %% Kennzahlen: ntu = ka / w_min, r = w_min / w_max

def _poisson_rest(x, anzahl):
    """1 − exp(−x) · Σ x^k / k! für die oberen Grenzen 0 … anzahl−1 der Summe"""
    k = np.arange(anzahl)
    log_fakultaet = np.concatenate([[0], np.cumsum(np.log(np.arange(1, anzahl)))])
    return 1 - np.cumsum(np.exp(k * math.log(x) - x - log_fakultaet))


def wirkungsgrad(art, ntu, r):
    """Übertragener Wärmestrom im Verhältnis zum größtmöglichen"""
    if ntu <= 0:
        return 0.0
    if r == 0:                          # eine Seite mit konstanter Temperatur, Stromführung ohne Einfluss
        return -math.expm1(-ntu)
    if art == GLEICHSTROM:
        return -math.expm1(-ntu * (1 + r)) / (1 + r)
    if art == GEGENSTROM:
        if r == 1:
            return ntu / (1 + ntu)
        e = -math.expm1(-ntu * (1 - r))     # genau auch für fast gleiche Wärmekapazitätsströme
        return e / (1 - r + r * e)
    anzahl = int(ntu + 12 * math.sqrt(ntu) + 30)    # reiner Kreuzstrom, Reihe von Nußelt
    return float(np.sum(_poisson_rest(ntu, anzahl) * _poisson_rest(r * ntu, anzahl)) / (r * ntu))


def groesster_wirkungsgrad(art, r):
    return 1 / (1 + r) if art == GLEICHSTROM else 1.0


def _ergebnis(t1, t2, w1, w2, ka, eps):
    w_min = min(w1, w2)
    q = eps * w_min * (t1 - t2)
    return Ergebnis(q, t1 - q / w1, t2 + q / w2, ka, ka / w_min, eps, q / ka if ka else t1 - t2)


def nachrechnen(art, t1, t2, w1, w2, ka):
    """Austrittstemperaturen bei gegebener Übertragungsfähigkeit"""
    w_min, w_max = sorted((w1, w2))
    return _ergebnis(t1, t2, w1, w2, ka, wirkungsgrad(art, ka / w_min, w_min / w_max))


def auslegen(art, t1, t2, w1, w2, q):
    """Nötige Übertragungsfähigkeit für den Wärmestrom q"""
    w_min, w_max = sorted((w1, w2))
    r = w_min / w_max
    eps = q / (w_min * (t1 - t2))
    if eps >= min(groesster_wirkungsgrad(art, r), 1) or eps > wirkungsgrad(art, NTU_MAX, r):
        grenze = wirkungsgrad(art, NTU_MAX, r) * w_min * (t1 - t2)
        raise NichtErreichbar(grenze)
    unten, oben = 0.0, float(NTU_MAX)
    for _ in range(60):
        mitte = (unten + oben) / 2
        if wirkungsgrad(art, mitte, r) < eps:
            unten = mitte
        else:
            oben = mitte
    return _ergebnis(t1, t2, w1, w2, oben * w_min, eps)


# %% Temperaturverläufe

def verlauf(art, t1, t2, w1, w2, ergebnis, punkte=101):
    """(Anteil der Fläche 0…1, Temperatur Fluid 1, Temperatur Fluid 2); Fluid 1 strömt von links nach rechts"""
    x = np.linspace(0, 1, punkte)
    n1, n2 = ergebnis.ka / w1, ergebnis.ka / w2
    if art == GEGENSTROM:
        n2 = -n2                                # Fluid 2 tritt links aus und strömt nach links
    summe = n1 + n2

    def integral(weg):
        """Integral von exp(−|summe| · weg)"""
        return weg if abs(summe) < 1e-9 else -np.expm1(-abs(summe) * weg) / abs(summe)

    if summe >= 0:      # der Temperaturunterschied nimmt nach rechts ab: von links rechnen
        links2 = ergebnis.t2_aus if art == GEGENSTROM else t2
        unterschied = t1 - links2
        return x, t1 - n1 * unterschied * integral(x), links2 + n2 * unterschied * integral(x)
    # Er nimmt nach rechts zu (nur Gegenstrom): von rechts rechnen. Von links würden bei großer Fläche
    # winzige Rundungsfehler exponentiell wachsen.
    unterschied = ergebnis.t1_aus - t2
    return x, ergebnis.t1_aus + n1 * unterschied * integral(1 - x), t2 - n2 * unterschied * integral(1 - x)


def kreuzstromfeld(t1, t2, w1, w2, ka, n=60):
    """Temperaturen im reinen Kreuzstrom auf n × n Feldern: (Feld 1, Feld 2, Austritt 1 über y, Austritt 2 über x).

    Fluid 1 strömt in x-Richtung (Spalten), Fluid 2 in y-Richtung (Zeilen). Innerhalb eines Feldes klingt der
    Temperaturunterschied exponentiell ab, deshalb bleiben die Werte auch bei sehr großer Fläche plausibel.
    """
    a, b = ka / w1 / n, ka / w2 / n
    mittel = -math.expm1(-(a + b)) / (a + b)    # mittlerer Unterschied im Feld, bezogen auf den am Eintritt
    feld1, feld2 = np.empty((n, n)), np.empty((n, n))
    ein1, ein2 = np.full(n, float(t1)), np.full(n, float(t2))   # Eintritt je Zeile bzw. je Spalte
    # Felder einer Diagonalen hängen nicht voneinander ab und werden gemeinsam berechnet
    for diagonale in range(2 * n - 1):
        zeile = np.arange(max(0, diagonale - n + 1), min(diagonale, n - 1) + 1)
        spalte = diagonale - zeile
        unterschied = (ein1[zeile] - ein2[spalte]) * mittel
        aus1, aus2 = ein1[zeile] - a * unterschied, ein2[spalte] + b * unterschied
        feld1[zeile, spalte], feld2[zeile, spalte] = (ein1[zeile] + aus1) / 2, (ein2[spalte] + aus2) / 2
        ein1[zeile], ein2[spalte] = aus1, aus2
    return feld1, feld2, ein1, ein2
