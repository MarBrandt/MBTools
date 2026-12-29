"""Einfache Prozesse mit Reinstoffen und Kältemitteln: Drossel, Verdichter, Turbine, Wärmepumpe, Dampfkraft."""
import numpy as np
import pandas as pd

from core.stoffdaten import StoffdatenError, grenzen, zustand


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
    # Abstand, weil CoolProp genau auf der Sättigungslinie mit p und T nicht rechnet
    if unten["h"] < sieden["h"] and unten["T"] < sieden["T"] - 0.01:
        punkte += [zustand(name, p=p, T=t) for t in np.linspace(unten["T"], sieden["T"], 6)[1:-1]] + [sieden]
    if oben["h"] > tau["h"] and oben["T"] > tau["T"] + 0.01:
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


def dampfkraft(name, p_verdampfung, ueberhitzung, t_kondensation, eta_turbine, eta_pumpe, eta_generator, waerme,
               graedigkeit=None):
    """Clausius-Rankine-Prozess oder Organic Rankine Cycle ohne Druckverluste.

    Druck in bar, Temperaturen in °C, zugeführte Wärme in kW. graedigkeit: kleinste Temperaturdifferenz in K im
    internen Wärmeübertrager, None = ohne. Er wärmt die Flüssigkeit nach der Pumpe mit dem Abdampf vor.
    """
    if p_verdampfung >= grenzen(name)["p_krit"]:
        raise StoffdatenError("Der Verdampfungsdruck liegt über dem kritischen Druck. Überkritische Kreise rechnet "
                              "die Seite nicht.")
    dampf = zustand(name, p=p_verdampfung, x=1)
    if t_kondensation >= dampf["T"]:
        raise StoffdatenError("Die Verdampfungstemperatur muss über der Kondensationstemperatur liegen.")
    z1 = zustand(name, T=t_kondensation, x=0)
    pk = z1["p"]
    ideal = zustand(name, p=p_verdampfung, s=z1["s"])
    z2 = zustand(name, p=p_verdampfung, h=z1["h"] + (ideal["h"] - z1["h"]) / eta_pumpe)
    z3 = zustand(name, p=p_verdampfung, T=dampf["T"] + ueberhitzung) if ueberhitzung > 0 else dampf
    z4 = turbine(name, z3, pk, eta_turbine)

    # interner Wärmeübertrager: die Grädigkeit muss am kalten und am warmen Ende eingehalten sein
    q_intern = 0.0
    if graedigkeit is not None and z4["T"] - graedigkeit > z2["T"]:
        siedend = zustand(name, p=p_verdampfung, x=0)
        q_abdampf = z4["h"] - zustand(name, p=pk, T=z2["T"] + graedigkeit)["h"]
        t_warm = z4["T"] - graedigkeit
        vorgewaermt = siedend if t_warm >= siedend["T"] - 0.01 else zustand(name, p=p_verdampfung, T=t_warm)
        q_intern = max(0.0, min(q_abdampf, vorgewaermt["h"] - z2["h"]))
    z2r, z4r = z2, z4
    if q_intern > 0:
        z2r = zustand(name, p=p_verdampfung, h=z2["h"] + q_intern)
        z4r = zustand(name, p=pk, h=z4["h"] - q_intern)

    massenstrom = waerme / (z3["h"] - z2r["h"])     # kg/s
    p_turbine, p_pumpe = massenstrom * (z3["h"] - z4["h"]), massenstrom * (z2["h"] - z1["h"])
    netto = p_turbine * eta_generator - p_pumpe
    punkte = [("1", z1), ("2", z2), ("3", z3), ("4", z4)]
    if q_intern > 0:
        punkte = [("1", z1), ("2", z2), ("2r", z2r), ("3", z3), ("4", z4), ("4r", z4r)]
    return {"punkte": punkte, "p_generator": p_turbine * eta_generator, "p_pumpe": p_pumpe, "p_netto": netto,
            "wirkungsgrad": netto / waerme, "q_kondensator": massenstrom * (z4r["h"] - z1["h"]),
            "q_intern": massenstrom * q_intern, "massenstrom": massenstrom * 3600, "p_turbine": p_turbine,
            "volumenstrom_aus": massenstrom * z4["v"] * 3600,
            "verlauf": [spalten([z1, z2]), _isobare(name, p_verdampfung, z2, z3), spalten([z3, z4]),
                        _isobare(name, pk, z4, z1)]}
