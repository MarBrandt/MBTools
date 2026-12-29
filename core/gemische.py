"""Feuchte Luft, Wasser-Glykol und Gasgemische mit CoolProp.

Nach außen gelten °C, bar (absolut), g/kg, kJ/kg und kg/m³.
"""
import math

import numpy as np
import pandas as pd
from CoolProp.CoolProp import HAPropsSI, PhaseSI, PropsSI

from core.stoffdaten import ATMOSPHAERE, NULLPUNKT_C, StoffdatenError

# %% Feuchte Luft

R0 = 2501.0     # Verdampfungsenthalpie bei 0 °C in kJ/kg, legt nur die Neigung im h-x-Diagramm fest

# zweite Eingabegröße: (Kürzel in CoolProp, Umrechnung in SI)
FEUCHTE = {
    "Relative Feuchte φ in %": ("R", lambda w: w / 100),
    "Absolute Feuchte x in g/kg": ("W", lambda w: w / 1000),
    "Taupunkt in °C": ("D", lambda w: w + NULLPUNKT_C),
    "Feuchtkugeltemperatur in °C": ("B", lambda w: w + NULLPUNKT_C),
}


def _ha(groesse, *si):
    """HAPropsSI, nicht berechenbare Werte sind NaN"""
    try:
        wert = HAPropsSI(groesse, *si)
    except ValueError:
        return math.nan
    return wert if math.isfinite(wert) else math.nan


def feuchte_luft(p, t, groesse, wert):
    """Zustand aus Druck in bar, Temperatur in °C und einer Feuchtegröße aus FEUCHTE. x und h je kg trockene Luft."""
    if not 0.1 <= p <= 50:
        raise StoffdatenError("Der absolute Druck muss zwischen 0,1 und 50 bar liegen.")
    if not -50 <= t <= 200:
        raise StoffdatenError("Die Temperatur muss zwischen −50 und 200 °C liegen.")
    kuerzel, umrechnen = FEUCHTE[groesse]
    if kuerzel == "R" and not 0 <= wert <= 100:
        raise StoffdatenError("Die relative Feuchte muss zwischen 0 und 100 % liegen.")
    if kuerzel == "W" and wert < 0:
        raise StoffdatenError("Die absolute Feuchte darf nicht negativ sein.")
    if kuerzel in "DB" and wert > t:
        raise StoffdatenError("Taupunkt und Feuchtkugeltemperatur können nicht über der Lufttemperatur liegen.")
    luft = ("T", t + NULLPUNKT_C, "P", p * 1e5)
    if kuerzel == "W":
        gesaettigt = _ha("W", *luft, "R", 1.0) * 1000
        if wert > gesaettigt:
            text = f"{gesaettigt:.2f}".replace(".", ",")
            raise StoffdatenError(f"Bei dieser Temperatur nimmt die Luft höchstens {text} g/kg auf. "
                                  "Der Rest fällt als Nebel oder Kondensat aus.")
    x = wert / 1000 if kuerzel == "W" else _ha("W", *luft, kuerzel, umrechnen(wert))
    if kuerzel in "DB" and wert == t:
        x = _ha("W", *luft, "R", 1.0)
    phi = _ha("R", *luft, "W", x) if math.isfinite(x) else math.nan
    # genau an der Sättigung scheitert die Rückrechnung in CoolProp
    if math.isnan(phi) and abs(x - _ha("W", *luft, "R", 1.0)) < 1e-3 * x:
        phi = 1.0
    if not (math.isfinite(x) and math.isfinite(phi)) or x < 0 or phi > 1.0005:
        raise StoffdatenError("Für diese Eingabe gibt es keinen berechenbaren Zustand. "
                              "Über 100 °C ist bei Umgebungsdruck nur eine kleinere relative Feuchte möglich.")
    v = _ha("V", *luft, "W", x)
    return {"T": t, "phi": phi * 100, "x": x * 1000, "h": _ha("H", *luft, "W", x) / 1e3,
            "tau": _ha("D", *luft, "W", x) - NULLPUNKT_C if x > 0 else math.nan,
            "feuchtkugel": _ha("B", *luft, "W", x) - NULLPUNKT_C,
            "rho": (1 + x) / v, "v": v, "p_dampf": _ha("P_w", *luft, "W", x) / 100}


def _hx_punkte(t, x, h):
    """y ist die schiefwinklige Enthalpieachse des Mollier-Diagramms: h ohne Verdampfungswärme"""
    df = pd.DataFrame({"T": t, "x": x, "h": h}, dtype=float)
    df["y"] = df["h"] - R0 * df["x"] / 1000
    return df.replace([np.inf, -np.inf], np.nan).dropna()


def hx_linien(p, t_min, t_max, x_max):
    """Linien des h-x-Diagramms: {"T": [(Wert, DataFrame T, x, h, y)], "phi": ..., "h": ..., "achse": [(T, y)]}"""
    druck = ("P", p * 1e5)
    schritt = 5 if t_max - t_min <= 90 else 10 if t_max - t_min <= 150 else 20
    temperaturen = np.arange(math.ceil(t_min / schritt), math.floor(t_max / schritt) + 1) * schritt
    linien = {"T": [], "phi": [], "h": [], "achse": []}
    for t in temperaturen:
        luft = ("T", t + NULLPUNKT_C, *druck)
        gesaettigt = _ha("W", *luft, "R", 1.0) * 1000
        ende = min(gesaettigt, x_max) if gesaettigt > 0 else x_max
        x = np.linspace(0, ende, 12)
        linien["T"].append((float(t), _hx_punkte(t, x, [_ha("H", *luft, "W", w / 1000) / 1e3 for w in x])))
        linien["achse"].append((float(t), _ha("H", *luft, "W", 0.0) / 1e3))
    for phi in (10, 20, 30, 40, 50, 60, 70, 80, 90, 100):
        t = np.linspace(t_min, t_max, 70)
        x = np.array([_ha("W", "T", w + NULLPUNKT_C, *druck, "R", phi / 100) * 1000 for w in t])
        gut = np.isfinite(x) & (x >= 0) & (x <= 1.3 * x_max)
        t, x = t[gut], x[gut]
        h = [_ha("H", "T", a + NULLPUNKT_C, *druck, "W", b / 1000) / 1e3 for a, b in zip(t, x)]
        linien["phi"].append((float(phi), _hx_punkte(t, x, h)))
    # Linien gleicher Enthalpie sind Geraden zwischen trockener Luft und Sättigung
    h_max = _ha("H", "T", t_max + NULLPUNKT_C, *druck, "W", x_max / 1000) / 1e3
    h_schritt = next(s for s in (10, 20, 50, 100, 200, 500, 1000) if (h_max - t_min) / s <= 16)
    saettigung = linien["phi"][-1][1]
    for h in np.arange(math.ceil(t_min / h_schritt), math.floor(h_max / h_schritt) + 1) * h_schritt:
        x_ende = np.interp(h, saettigung["h"], saettigung["x"])
        x = np.linspace(0, min(x_ende, x_max), 12)
        linien["h"].append((float(h), _hx_punkte(0, x, h)))
    return linien


# %% Wasser-Glykol

GLYKOL = {"Ethylenglykol": "MEG", "Propylenglykol": "MPG"}
P_GLYKOL = 3e5      # Pa, der Einfluss des Drucks auf die Flüssigkeit ist vernachlässigbar


def frostschutz(art, anteil):
    """Gefriertemperatur in °C, Anteil in Masse-%"""
    if anteil == 0:
        return 0.0
    return PropsSI("T_freeze", "T", NULLPUNKT_C + 20, "P", P_GLYKOL, f"INCOMP::{GLYKOL[art]}[{anteil / 100}]") - NULLPUNKT_C


def glykol(art, anteil, t):
    """Stoffwerte der Mischung, Anteil in Masse-%, t in °C"""
    if not 0 <= anteil <= 60:
        raise StoffdatenError("Der Glykolanteil muss zwischen 0 und 60 % liegen.")
    frost = frostschutz(art, anteil)
    if t <= frost:
        text = f"{frost:.1f}".replace(".", ",").replace("-", "−")
        raise StoffdatenError(f"Bei dieser Temperatur gefriert die Mischung, die Gefriertemperatur ist {text} °C.")
    if t > 100:
        raise StoffdatenError("Die Stoffwerte gelten nur bis 100 °C.")
    stoff = "Water" if anteil == 0 else f"INCOMP::{GLYKOL[art]}[{anteil / 100}]"
    rho, cp, eta, lam = (PropsSI(k, "T", t + NULLPUNKT_C, "P", P_GLYKOL, stoff) for k in "DCVL")
    return {"frost": frost, "rho": rho, "cp": cp / 1e3, "eta": eta * 1e3, "nu": eta / rho * 1e6, "lambda": lam,
            "Pr": eta * cp / lam, "rho_cp": rho * cp / 3.6e6}


def glykol_tabelle(art, anteil, schritt=5):
    """Stoffwerte von der Gefriertemperatur bis 100 °C"""
    frost = frostschutz(art, anteil)
    start = math.floor(frost / schritt + 1) * schritt
    zeilen = [{"T": float(t), **glykol(art, anteil, float(t))} for t in range(start, 101, schritt)]
    return pd.DataFrame(zeilen)


# %% Gasgemische

# Komponente: (Name in CoolProp, Brennwert in kJ/mol bei 25 °C nach ISO 6976, Mol Wasser je Mol bei der Verbrennung)
KOMPONENTEN = {
    "Methan": ("Methane", 890.58, 2),
    "Ethan": ("Ethane", 1560.69, 3),
    "Propan": ("Propane", 2219.17, 4),
    "Stickstoff": ("Nitrogen", 0.0, 0),
    "CO₂": ("CarbonDioxide", 0.0, 0),
    "Wasserstoff": ("Hydrogen", 285.83, 1),
}
VERDAMPFUNG_WASSER = 44.01      # kJ/mol bei 25 °C

VORLAGEN = {        # Mol-% in der Reihenfolge von KOMPONENTEN, typische Beispielwerte
    "Erdgas H": (93.0, 4.0, 1.0, 1.0, 1.0, 0.0),
    "Erdgas H + 20 % H₂": (74.4, 3.2, 0.8, 0.8, 0.8, 20.0),
    "Biogas": (55.0, 0.0, 0.0, 1.0, 44.0, 0.0),
}


def gasgemisch(anteile, p, t):
    """Stoffwerte und Brennwerte. anteile: Mol-% in der Reihenfolge von KOMPONENTEN, p in bar, t in °C"""
    summe = sum(anteile)
    if min(anteile) < 0 or abs(summe - 100) > 0.01:
        text = f"{summe:.2f}".replace(".", ",")
        raise StoffdatenError(f"Die Summe der Anteile muss 100 Mol-% ergeben, zurzeit sind es {text} Mol-%.")
    if not 0 < p <= 300:
        raise StoffdatenError("Der absolute Druck muss größer als 0 und höchstens 300 bar sein.")
    if not -50 <= t <= 300:
        raise StoffdatenError("Die Temperatur muss zwischen −50 und 300 °C liegen.")
    gewaehlt = [(KOMPONENTEN[name], anteil / summe) for name, anteil in zip(KOMPONENTEN, anteile) if anteil > 0]
    stoff = "HEOS::" + "&".join(f"{k[0]}[{x:.8f}]" for k, x in gewaehlt)
    if len(gewaehlt) == 1:
        stoff = gewaehlt[0][0][0]
    zustand = ("T", t + NULLPUNKT_C, "P", p * 1e5, stoff)

    def wert(groesse):
        try:
            ergebnis = PropsSI(groesse, *zustand)
        except ValueError:
            return math.nan
        return ergebnis if math.isfinite(ergebnis) else math.nan

    rho, x = wert("D"), wert("Q")
    norm = PropsSI("D", "T", NULLPUNKT_C, "P", ATMOSPHAERE * 1e5, stoff)
    if not math.isfinite(rho):
        raise StoffdatenError("Für diese Zusammensetzung findet CoolProp bei diesem Zustand keine Lösung.")
    if 0 <= x < 1 or PhaseSI(*zustand) == "liquid":
        raise StoffdatenError("Bei diesem Zustand ist das Gemisch ganz oder teilweise flüssig. "
                              "Die Seite rechnet nur gasförmige Gemische.")
    m = PropsSI("M", stoff)     # kg/mol
    brennwert = sum(k[1] * x for k, x in gewaehlt)
    heizwert = brennwert - VERDAMPFUNG_WASSER * sum(k[2] * x for k, x in gewaehlt)
    je_m3 = norm / m / 3600     # kJ/mol -> kWh/m³ im Normzustand
    dichteverhaeltnis = norm / PropsSI("D", "T", NULLPUNKT_C, "P", ATMOSPHAERE * 1e5, "Air")
    cp, cv = wert("C") / 1e3, wert("O") / 1e3
    return {"rho": rho, "rho_norm": norm, "M": m * 1e3, "Z": wert("Z"), "cp": cp, "kappa": cp / cv,
            "eta": wert("V") * 1e6, "schall": wert("A"), "d": dichteverhaeltnis,
            "Hs": brennwert * je_m3, "Hi": heizwert * je_m3, "Hi_kg": heizwert / m / 3600,
            "Ws": brennwert * je_m3 / math.sqrt(dichteverhaeltnis)}
