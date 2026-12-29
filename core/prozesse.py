"""Einfache Prozesse mit Reinstoffen und Kältemitteln: Drossel, Verdichter, Turbine, Wärmepumpe."""
import numpy as np
import pandas as pd

from core.stoffdaten import StoffdatenError, zustand


def spalten(zustaende):
    """Verlauf durch die Zustände für das Diagramm"""
    return pd.DataFrame([{k: z[k] for k in ("T", "p", "h", "s")} for z in zustaende])


def drossel(name, ein, p2):
    """Druckminderung bei gleicher Enthalpie"""
    if p2 >= ein["p"]:
        raise StoffdatenError("Bei der Drossel muss der Enddruck unter dem Eintrittsdruck liegen.")
    return zustand(name, p=p2, h=ein["h"])


def verdichter(name, ein, p2, eta):
    """Adiabate Verdichtung, eta: isentroper Wirkungsgrad (0 bis 1)"""
    if p2 <= ein["p"]:
        raise StoffdatenError("Beim Verdichter muss der Enddruck über dem Eintrittsdruck liegen.")
    ideal = zustand(name, p=p2, s=ein["s"])
    return zustand(name, p=p2, h=ein["h"] + (ideal["h"] - ein["h"]) / eta)


def turbine(name, ein, p2, eta):
    """Adiabate Entspannung, eta: isentroper Wirkungsgrad (0 bis 1)"""
    if p2 >= ein["p"]:
        raise StoffdatenError("Bei der Turbine muss der Enddruck unter dem Eintrittsdruck liegen.")
    ideal = zustand(name, p=p2, s=ein["s"])
    return zustand(name, p=p2, h=ein["h"] - (ein["h"] - ideal["h"]) * eta)


def _isobare(name, p, von, nach):
    """Verlauf bei konstantem Druck zwischen zwei Zuständen, auch durch das Nassdampfgebiet"""
    sieden, tau = zustand(name, p=p, x=0), zustand(name, p=p, x=1)
    unten, oben = sorted((von, nach), key=lambda z: z["h"])
    punkte = [unten]
    if unten["h"] < sieden["h"]:
        punkte += [zustand(name, p=p, T=t) for t in np.linspace(unten["T"], sieden["T"], 6)[1:-1]] + [sieden]
    if oben["h"] > tau["h"]:
        punkte += [tau] + [zustand(name, p=p, T=t) for t in np.linspace(tau["T"], oben["T"], 12)[1:-1]]
    punkte.append(oben)
    return spalten(punkte if unten is von else punkte[::-1])


def waermepumpe(name, t_verdampfung, t_kondensation, ueberhitzung, unterkuehlung, eta, heizleistung):
    """Einstufiger Kreis ohne Druckverluste. Temperaturen in °C (bei Gemischen am Taupunkt), Leistung in kW"""
    if t_kondensation <= t_verdampfung:
        raise StoffdatenError("Die Kondensationstemperatur muss über der Verdampfungstemperatur liegen.")
    p0 = zustand(name, T=t_verdampfung, x=1)["p"]
    pk = zustand(name, T=t_kondensation, x=1)["p"]
    siedend = zustand(name, p=pk, x=0)
    z1 = zustand(name, p=p0, T=t_verdampfung + ueberhitzung) if ueberhitzung > 0 else zustand(name, p=p0, x=1)
    z2 = verdichter(name, z1, pk, eta)
    z3 = zustand(name, p=pk, T=siedend["T"] - unterkuehlung) if unterkuehlung > 0 else siedend
    z4 = drossel(name, z3, p0)
    if z4["h"] >= z1["h"] or z3["T"] <= z4["T"]:
        raise StoffdatenError("Mit dieser Unterkühlung ergibt sich kein sinnvoller Kreis. Wähle einen kleineren Wert.")
    massenstrom = heizleistung / (z2["h"] - z3["h"])     # kg/s
    return {"zustaende": [z1, z2, z3, z4],
            "cop": (z2["h"] - z3["h"]) / (z2["h"] - z1["h"]),
            "p_verdichter": massenstrom * (z2["h"] - z1["h"]), "q_verdampfer": massenstrom * (z1["h"] - z4["h"]),
            "massenstrom": massenstrom * 3600, "volumenstrom": massenstrom * z1["v"] * 3600,
            "druckverhaeltnis": pk / p0,
            "verlauf": [spalten([z1, z2]), _isobare(name, pk, z2, z3), spalten([z3, z4]),
                        _isobare(name, p0, z4, z1)]}
