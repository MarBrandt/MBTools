"""Stoffwerte von Reinstoffen und Kältemitteln mit CoolProp.

Nach außen gelten °C, bar (absolut), kJ/kg, kJ/(kg·K) und kg/m³. CoolProp selbst rechnet in K, Pa und J.
"""
import math
from collections import namedtuple
from functools import lru_cache

import numpy as np
import pandas as pd
from CoolProp import AbstractState
from CoolProp.CoolProp import PhaseSI, PropsSI
from fluprodia import FluidPropertyDiagram

NULLPUNKT_C = 273.15
ATMOSPHAERE = 1.01325   # bar

# Gemische rechnet CoolProp auf zwei Arten:
# PSEUDO: wie ein Reinstoff, Zustände im Nassdampf nur über den Druck (nicht über die Temperatur)
# GEMISCH: aus den Bestandteilen, nahe dem kritischen Punkt findet CoolProp teils keine Lösung
REIN, PSEUDO, GEMISCH = "rein", "pseudo", "gemisch"

# p, t: Vorgabewerte der Eingabefelder in bar und °C
Stoff = namedtuple("Stoff", "coolprop p t nullpunkt art", defaults=[REIN])

DAMPFTAFEL = "u = 0 und s = 0 für siedendes Wasser am Tripelpunkt (0,01 °C), wie in der Dampftafel"
KAELTETECHNIK = "h = 200 kJ/kg und s = 1 kJ/(kg·K) für siedende Flüssigkeit bei 0 °C"
SIEDEPUNKT = "h = 0 und s = 0 für siedende Flüssigkeit bei 1,01325 bar"
COOLPROP = "Vorgabe von CoolProp"

STOFFE = {
    "Wasser / Dampf": Stoff("Water", 10.0, 250.0, DAMPFTAFEL),
    "Luft (trocken)": Stoff("Air", ATMOSPHAERE, 20.0, SIEDEPUNKT, PSEUDO),
    "Stickstoff": Stoff("Nitrogen", ATMOSPHAERE, 20.0, COOLPROP),
    "Sauerstoff": Stoff("Oxygen", ATMOSPHAERE, 20.0, COOLPROP),
    "Wasserstoff": Stoff("Hydrogen", ATMOSPHAERE, 20.0, SIEDEPUNKT),
    "Methan": Stoff("Methane", ATMOSPHAERE, 20.0, SIEDEPUNKT),
    "CO₂ (R744)": Stoff("CarbonDioxide", 20.0, 20.0, KAELTETECHNIK),
    "Ammoniak (R717)": Stoff("Ammonia", ATMOSPHAERE, 20.0, KAELTETECHNIK),
    "Propan (R290)": Stoff("Propane", ATMOSPHAERE, 20.0, KAELTETECHNIK),
    "Isobutan (R600a)": Stoff("IsoButane", ATMOSPHAERE, 20.0, KAELTETECHNIK),
}
for _name in ("R32", "R134a", "R1234yf", "R1234ze(E)", "R1233zd(E)", "R245fa"):
    STOFFE[_name] = Stoff(_name, ATMOSPHAERE, 20.0, KAELTETECHNIK)
for _name in ("R404A", "R407C", "R410A", "R507A"):
    STOFFE[_name] = Stoff(_name, ATMOSPHAERE, 20.0, KAELTETECHNIK, PSEUDO)
for _name in ("R448A", "R452B", "R454B", "R454C", "R513A"):
    STOFFE[_name] = Stoff(_name + ".mix", ATMOSPHAERE, 20.0, KAELTETECHNIK, GEMISCH)

KAELTEMITTEL = [_name for _name, _stoff in STOFFE.items() if _stoff.nullpunkt == KAELTETECHNIK]

# weitere Arbeitsmittel für den Organic Rankine Cycle
STOFFE["Cyclopentan"] = Stoff("Cyclopentane", ATMOSPHAERE, 20.0, KAELTETECHNIK)
STOFFE["Toluol"] = Stoff("Toluene", ATMOSPHAERE, 20.0, KAELTETECHNIK)
STOFFE["Siloxan MM"] = Stoff("MM", ATMOSPHAERE, 20.0, KAELTETECHNIK)

# Eingabegröße: (Kürzel in CoolProp, Umrechnung in SI)
_EINGABE = {
    "T": ("T", lambda w: w + NULLPUNKT_C),
    "p": ("P", lambda w: w * 1e5),
    "x": ("Q", lambda w: w),
    "h": ("H", lambda w: w * 1e3),
    "s": ("S", lambda w: w * 1e3),
}

_PHASE = {
    "liquid": "flüssig",
    "gas": "gasförmig",
    "twophase": "Nassdampf",
    "supercritical": "überkritisch",
    "supercritical_liquid": "flüssig, p über kritisch",
    "supercritical_gas": "gasförmig, T über kritisch",
    "critical_point": "kritischer Punkt",
}


class StoffdatenError(Exception):
    """Zustand nicht berechenbar; der Text ist für die Oberfläche gedacht."""


def _zahl(wert):
    return f"{wert:.4g}".replace(".", ",").replace("-", "−") if abs(wert) < 1000 else f"{wert:.0f}"


@lru_cache(maxsize=None)
def _versatz(stoff):
    """Verschiebung von h und s in SI gegenüber CoolProp, damit der angegebene Nullpunkt gilt"""
    if stoff.nullpunkt != KAELTETECHNIK:
        return 0.0, 0.0
    return tuple(soll - PropsSI(groesse, "T", NULLPUNKT_C, "Q", 0, stoff.coolprop)
                 for groesse, soll in (("H", 200e3), ("S", 1e3)))


@lru_cache(maxsize=None)
def grenzen(name):
    """Gültiger Bereich des Stoffs in °C und bar"""
    f = STOFFE[name].coolprop
    return {"t_min": PropsSI("Tmin", f) - NULLPUNKT_C, "t_max": PropsSI("Tmax", f) - NULLPUNKT_C,
            "p_max": PropsSI("pmax", f) / 1e5, "p_tripel": PropsSI("ptriple", f) / 1e5,
            "t_krit": PropsSI("Tcrit", f) - NULLPUNKT_C, "p_krit": PropsSI("pcrit", f) / 1e5}


def bereich_text(name):
    g = grenzen(name)
    return (f"Gültiger Bereich für {name}: {_zahl(g['t_min'])} bis {_zahl(g['t_max'])} °C, "
            f"bis {_zahl(g['p_max'])} bar. Nassdampf gibt es nur unter dem kritischen Punkt "
            f"({_zahl(g['t_krit'])} °C, {_zahl(g['p_krit'])} bar).")


def _pruefen(name, eingabe):
    """Fehler abfangen, die CoolProp nur auf Englisch oder gar nicht meldet"""
    g = grenzen(name)
    p, t, x = eingabe.get("p"), eingabe.get("T"), eingabe.get("x")
    if p is not None and p <= 0:
        raise StoffdatenError("Der absolute Druck muss größer als 0 bar sein.")
    if p is not None and p > g["p_max"]:
        raise StoffdatenError("Der Druck liegt über dem gültigen Bereich.")
    if t is not None and not g["t_min"] <= t <= g["t_max"]:
        raise StoffdatenError("Die Temperatur liegt außerhalb des gültigen Bereichs.")
    if x is None:
        return
    if not 0 <= x <= 1:
        raise StoffdatenError("Der Dampfgehalt muss zwischen 0 und 1 liegen.")
    if (p is not None and p > g["p_krit"]) or (t is not None and t > g["t_krit"]):
        raise StoffdatenError("Oberhalb des kritischen Punkts gibt es keinen Nassdampf. Wähle p und T als Eingabe.")
    if p is not None and p < g["p_tripel"]:
        raise StoffdatenError("Unterhalb des Tripelpunkts gibt es keine siedende Flüssigkeit.")
    if STOFFE[name].art == PSEUDO and t is not None and 0 < x < 1:
        raise StoffdatenError(f"{name} ist ein Gemisch: Bei gegebener Temperatur geht nur x = 0 oder x = 1. "
                              "Für Werte dazwischen wähle p und x als Eingabe.")


def zustand(name, **eingabe):
    """Stoffwerte aus zwei Größen, z. B. zustand("Wasser / Dampf", p=10, T=250). Nicht verfügbare Werte sind NaN."""
    _pruefen(name, eingabe)
    stoff = STOFFE[name]
    dh, ds = _versatz(stoff)
    si = []
    for groesse, wert in eingabe.items():
        kuerzel, umrechnen = _EINGABE[groesse]
        si += [kuerzel, umrechnen(wert) - {"h": dh, "s": ds}.get(groesse, 0.0)]

    if stoff.art == GEMISCH and ("h" in eingabe or "s" in eingabe):
        # nur einmal aufwendig T und x suchen, alle übrigen Werte folgen daraus
        try:
            x = PropsSI("Q", *si, stoff.coolprop)
            si = si[:2] + (["Q", x] if 0 <= x <= 1 else ["T", PropsSI("T", *si, stoff.coolprop)])
        except ValueError as error:
            raise StoffdatenError("Für diese Eingabe gibt es keinen berechenbaren Zustand.") from error

    def wert(groesse):
        return PropsSI(groesse, *si, stoff.coolprop)

    def wenn_verfuegbar(groesse):
        try:
            ergebnis = wert(groesse)
        except ValueError:
            return math.nan
        return ergebnis if math.isfinite(ergebnis) else math.nan

    try:
        t, p, rho, h, s, u, x = (wert(k) for k in ("T", "P", "D", "H", "S", "U", "Q"))
        phase = PhaseSI(*si, stoff.coolprop)
    except ValueError as error:
        text = str(error)
        if "Saturation pressure" in text:
            meldung = "Dieser Zustand liegt genau auf der Siedelinie. Wähle p und x oder T und x als Eingabe."
        elif "Two-phase inputs not supported" in text:
            meldung = "Dieser Zustand liegt zwischen Siede- und Taulinie. Wähle p und x als Eingabe."
        elif stoff.art == GEMISCH and "x" in eingabe:
            meldung = f"So nahe am kritischen Punkt findet CoolProp für das Gemisch {name} keine Lösung."
        elif "Tmelt" in text:
            meldung = "Bei diesem Zustand ist der Stoff fest. Berechnet werden nur Flüssigkeit und Gas."
        else:
            meldung = "Für diese Eingabe gibt es keinen berechenbaren Zustand."
        raise StoffdatenError(meldung) from error
    if not all(math.isfinite(w) for w in (t, p, rho, h, s, u)):
        raise StoffdatenError("Für diese Eingabe gibt es keinen berechenbaren Zustand.")
    g = grenzen(name)
    if not g["t_min"] - 0.01 <= t - NULLPUNKT_C <= g["t_max"] + 0.01:
        raise StoffdatenError("Die Temperatur dieses Zustands liegt außerhalb des gültigen Bereichs.")

    if not 0 <= x <= 1:
        x = math.nan
    phase = {0.0: "siedende Flüssigkeit", 1.0: "Sattdampf"}.get(x, _PHASE.get(phase, "–"))
    if stoff.art == GEMISCH and p / 1e5 > g["p_krit"] and t - NULLPUNKT_C > g["t_krit"]:
        phase = _PHASE["supercritical"]
    nass = 0 < x < 1    # cp, Viskosität und Wärmeleitfähigkeit sind im Nassdampf nicht definiert
    return {"T": t - NULLPUNKT_C, "p": p / 1e5, "rho": rho, "v": 1 / rho, "h": (h + dh) / 1e3, "s": (s + ds) / 1e3,
            "u": (u + dh) / 1e3, "x": x, "phase": phase,
            "cp": math.nan if nass else wenn_verfuegbar("C") / 1e3,
            "eta": math.nan if nass else wenn_verfuegbar("V") * 1e6,
            "lambda": math.nan if nass else wenn_verfuegbar("L")}


# %% Sättigung

def _saettigung(name, groesse, werte):
    """Siedende Flüssigkeit (1) und Sattdampf (2) für Temperaturen "T" in °C oder Drücke "p" in bar"""
    stoff = STOFFE[name]
    dh, ds = _versatz(stoff)
    kuerzel, umrechnen = _EINGABE[groesse]
    si = umrechnen(np.asarray(werte, dtype=float))

    def reihe(gesucht, x):
        try:
            ergebnis = np.atleast_1d(PropsSI(gesucht, kuerzel, si, "Q", np.full(len(si), float(x)), stoff.coolprop))
        except ValueError:      # CoolProp bricht nur ab, wenn kein einziger Wert berechenbar ist
            return np.full(len(si), np.nan)
        return np.where(np.isfinite(ergebnis), ergebnis, np.nan)

    df = pd.DataFrame()
    for nr, x in ((1, 0), (2, 1)):
        df[f"T{nr}"] = reihe("T", x) - NULLPUNKT_C
        df[f"p{nr}"] = reihe("P", x) / 1e5
        df[f"rho{nr}"] = reihe("D", x)
        df[f"h{nr}"] = (reihe("H", x) + dh) / 1e3
        df[f"s{nr}"] = (reihe("S", x) + ds) / 1e3
    return df


def _diagramm_t_min(coolprop):
    """Untere Temperatur der Diagramme in K: Tripelpunkt oder Siedetemperatur bei 0,005 bar"""
    if PropsSI("ptriple", coolprop) < 500:
        return PropsSI("T", "P", 500, "Q", 0, coolprop)
    return PropsSI("Tmin", coolprop)


def _phasenhuelle(name, p_min=0.1):
    """Sättigungslinie eines Gemischs ab p_min in bar, sie läuft auch durch den kritischen Punkt"""
    stoff = STOFFE[name]
    dh, ds = _versatz(stoff)
    gemisch = AbstractState("HEOS", stoff.coolprop)
    gemisch.build_phase_envelope("")
    d = gemisch.get_phase_envelope_data()
    m = gemisch.molar_mass()
    df = pd.DataFrame({"T": np.array(d.T) - NULLPUNKT_C, "p": np.array(d.p) / 1e5, "rho": np.array(d.rhomolar_vap) * m,
                       "h": (np.array(d.hmolar_vap) / m + dh) / 1e3, "s": (np.array(d.smolar_vap) / m + ds) / 1e3})
    # die Hülle beginnt mit Sattdampf und endet mit siedender Flüssigkeit
    spitze = int(df["p"].idxmax())
    dampf, fluessig = df.iloc[:spitze + 1], df.iloc[spitze:].iloc[::-1]
    return pd.concat([teil[teil["p"] >= p_min].reset_index(drop=True).add_suffix(nr)
                      for teil, nr in ((fluessig, "1"), (dampf, "2"))], axis=1)


def saettigungslinie(name, punkte=150):
    """Sättigungslinie für die Diagramme bis zum kritischen Punkt, dort mit dichteren Punkten"""
    if STOFFE[name].art == GEMISCH:
        return _phasenhuelle(name)
    stoff = STOFFE[name].coolprop
    unten = _diagramm_t_min(stoff)
    oben = PropsSI("Tcrit", stoff)
    t = oben - (oben - unten) * np.linspace(1, 0, punkte) ** 2
    return _saettigung(name, "T", t - NULLPUNKT_C).dropna()


def _runder_schritt(spanne, anzahl):
    """Schrittweite 1, 2 oder 5 mal Zehnerpotenz für ungefähr die gewünschte Anzahl Linien"""
    roh = spanne / anzahl
    zehner = 10.0 ** math.floor(math.log10(roh))
    return next(f * zehner for f in (1, 2, 5, 10) if f * zehner >= roh * 0.999)


def _vielfache(von, bis, schritt):
    return np.arange(math.ceil(von / schritt), math.floor(bis / schritt) + 1) * schritt


def _bereinigen(df, linie, t_max):
    """Unphysikalische Punkte einer Isolinie entfernen. Größere Lücken bleiben als Leerzeile, damit keine
    falsche Verbindungslinie entsteht."""
    unten = linie.iloc[0]
    gut = np.isfinite(df).all(axis=1) & df["T"].between(unten["T1"] - 0.5, t_max + 0.5)
    # unterhalb des Tripelpunkts bzw. des Diagramms gibt es links der Taulinie keine Flüssigkeit
    gut &= ~((df["p"] < unten["p1"] * 0.999) & (df["h"] < unten["h2"]))
    # vereinzelt liefert CoolProp bei hohem Druck eine falsche Lösung mit viel zu kleiner Enthalpie
    h_min, h_max = linie["h1"].min(), linie["h2"].max()
    gut &= df["h"] > h_min - 0.3 * (h_max - h_min)
    if not gut.any():
        return df[gut]
    df = df.where(gut)
    abschnitt = gut.ne(gut.shift()).cumsum()
    laenge = gut.groupby(abschnitt).transform("size")
    erste_der_luecke = ~abschnitt.duplicated()
    df = df[gut | ((laenge >= 3) & erste_der_luecke)]
    return df.loc[df["T"].first_valid_index():df["T"].last_valid_index()]


def isolinien(name):
    """Linien gleicher Werte für die Diagramme, berechnet mit fluprodia.

    Ergebnis: {"T": [(Wert, DataFrame mit T, p, h, s), ...], "p": ..., "vol": ..., "Q": ..., "h": ..., "s": ...}
    """
    stoff = STOFFE[name]
    if stoff.art == GEMISCH:
        return _isolinien_gemisch(name)
    f = stoff.coolprop
    dh, ds = _versatz(stoff)
    d = FluidPropertyDiagram(f)     # rechnet ohne weitere Angaben in SI

    d.T_min = _diagramm_t_min(f) + 0.001
    d.T_max = min(PropsSI("Tmax", f), 800 + NULLPUNKT_C)
    d.p_min, d.p_max = 100.0, min(PropsSI("pmax", f), 1000e5)
    d.v_min = 0.9 / PropsSI("D", "T", d.T_min, "Q", 0, f)
    d.v_max = 1 / PropsSI("D", "T", d.T_max, "P", d.p_min, f)

    # Temperaturen im Nassdampfgebiet dichter als darüber
    t_min, t_krit, t_max = (t - NULLPUNKT_C for t in (d.T_min, d.T_crit, d.T_max))
    grenze = min(t_krit + 0.6 * (t_krit - t_min), t_max)
    fein = _runder_schritt(t_krit - t_min, 12)
    grob = max(fein, _runder_schritt(max(t_max - grenze, 1), 16))
    temperaturen = np.unique(np.concatenate([_vielfache(t_min, grenze, fein), _vielfache(grenze, t_max, grob)]).round(6))
    druecke = np.array([m * 10.0 ** e for e in range(-2, 4) for m in (1, 2, 5)])
    druecke = druecke[druecke <= d.p_max / 1e5]
    volumen = 10.0 ** np.arange(math.ceil(math.log10(d.v_min)), math.floor(math.log10(d.v_max)) + 1)

    grenzwerte = saettigungslinie(name)
    werte = {"T": temperaturen, "p": druecke, "vol": volumen, "Q": np.linspace(0.1, 0.9, 9)}
    for k in "hs":
        unten, oben = grenzwerte[k + "1"].min(), grenzwerte[k + "2"].max()
        werte[k] = _vielfache(unten, oben + 0.7 * (oben - unten), _runder_schritt(oben - unten, 8))
    d.set_isolines(T=werte["T"] + NULLPUNKT_C, p=werte["p"] * 1e5, vol=werte["vol"], Q=werte["Q"],
                   h=werte["h"] * 1e3 - dh, s=werte["s"] * 1e3 - ds)
    d.calc_isolines()

    linien = {}
    for k, reihe in werte.items():
        daten = getattr(d, d.properties[k])["isoline_data"]
        linien[k] = []
        for i, wert in enumerate(reihe):
            if k == "p" and wert * 1e5 > d.p_crit:
                # überkritisch findet fluprodia über das Volumen teils falsche Zustände, über T ist es eindeutig
                df = _punkte(name, "T", np.linspace(d.T_min, d.T_max, 200), "P", np.full(200, wert * 1e5))
            else:
                punkte = daten[i]
                df = pd.DataFrame({"T": punkte["T"] - NULLPUNKT_C, "p": punkte["p"] / 1e5,
                                   "h": (punkte["h"] + dh) / 1e3, "s": (punkte["s"] + ds) / 1e3})
            df = _bereinigen(df, grenzwerte, t_max)
            if df["T"].count() > 1:
                linien[k].append((float(wert), df))
    if stoff.art == PSEUDO:
        _nassdampf_ergaenzen(name, linien, grenzwerte)
    return linien


def _punkte(name, *si):
    """T, p, h, s für Felder in SI; nicht berechenbare Punkte sind NaN"""
    stoff = STOFFE[name]
    dh, ds = _versatz(stoff)

    def reihe(groesse):
        try:
            werte = np.atleast_1d(PropsSI(groesse, *si, stoff.coolprop))
        except ValueError:
            return np.full(len(si[1]), np.nan)
        return np.where(np.isfinite(werte), werte, np.nan)

    return pd.DataFrame({"T": reihe("T") - NULLPUNKT_C, "p": reihe("P") / 1e5,
                         "h": (reihe("H") + dh) / 1e3, "s": (reihe("S") + ds) / 1e3})


def _nassdampf_ergaenzen(name, linien, grenzwerte):
    """Temperatur- und Dampfgehaltslinien im Nassdampf für Stoffe, die CoolProp dort nur über den Druck rechnet"""
    druecke = np.geomspace(grenzwerte["p1"].iloc[0], grenzwerte["p2"].iloc[-1] * 0.995, 60) * 1e5
    linien["Q"] = [(x, _punkte(name, "P", druecke, "Q", np.full(60, x)).dropna())
                   for x in np.linspace(0.1, 0.9, 9).round(1)]
    neu = []
    for t, df in linien["T"]:
        if grenzwerte["T1"].iloc[0] < t < min(grenzwerte["T1"].iloc[-1], grenzwerte["T2"].iloc[-1]) - 0.5:
            ende = _saettigung(name, "T", [t]).iloc[0]
            p = np.linspace(ende["p2"], ende["p1"], 9) * 1e5
            sieden, tau = (PropsSI("T", "P", p, "Q", np.full(9, q), STOFFE[name].coolprop) for q in (0.0, 1.0))
            x = np.clip((t + NULLPUNKT_C - sieden) / (tau - sieden), 0, 1)
            x[0], x[-1] = 1, 0
            nass = _punkte(name, "P", p, "Q", x)
            df = pd.concat([df[df["p"] < ende["p2"] * 0.9999], nass, df[df["p"] > ende["p1"] * 1.0001]],
                           ignore_index=True)
        neu.append((t, df))
    linien["T"] = neu


def _isolinien_gemisch(name):
    """Druck-, Temperatur- und Dampfgehaltslinien; fluprodia rechnet diese Gemische nicht zuverlässig"""
    huelle = _phasenhuelle(name)
    g = grenzen(name)
    sieden, tau = huelle[["T1", "p1"]].dropna(), huelle[["T2", "p2"]].dropna()
    p_spitze, t_spitze = tau["p2"].iloc[-1], min(sieden["T1"].max(), tau["T2"].max())
    t_min, t_max = sieden["T1"].iloc[0], g["t_max"]

    def einphasig(t, p):
        return _punkte(name, "T", np.asarray(t) + NULLPUNKT_C, "P", np.asarray(p) * 1e5)

    linien = {"T": [], "p": [], "vol": [], "Q": [], "h": [], "s": []}
    for p in [m * 10.0 ** e for e in range(-1, 3) for m in (1, 2, 5)]:
        if p < p_spitze:
            t1 = np.interp(np.log(p), np.log(sieden["p1"]), sieden["T1"])
            t2 = np.interp(np.log(p), np.log(tau["p2"]), tau["T2"])
            fluessig, gas = np.linspace(t_min, t1 - 0.3, 15), np.linspace(t2 + 0.3, t_max, 25)
            nass = _punkte(name, "P", np.full(11, p * 1e5), "Q", np.linspace(0, 1, 11))
            df = pd.concat([einphasig(fluessig, np.full(15, p)), nass, einphasig(gas, np.full(25, p))])
        else:
            df = einphasig(np.linspace(t_min, t_max, 50), np.full(50, p))
        linien["p"].append((p, df))
    schritt = _runder_schritt(t_spitze - t_min, 12)
    for t in _vielfache(t_min, t_max, schritt):
        if t < t_spitze - 0.5:
            p1 = np.exp(np.interp(t, sieden["T1"], np.log(sieden["p1"])))
            p2 = np.exp(np.interp(t, tau["T2"], np.log(tau["p2"])))
            gas, fluessig = np.geomspace(0.05, p2 * 0.99, 25), np.geomspace(p1 * 1.01, 500, 15)
            nass = _punkte(name, "T", np.full(11, t + NULLPUNKT_C), "Q", np.linspace(1, 0, 11))
            df = pd.concat([einphasig(np.full(25, t), gas), nass, einphasig(np.full(15, t), fluessig)])
        else:
            df = einphasig(np.full(50, t), np.geomspace(0.05, 500, 50))
        linien["T"].append((float(t), df))
    temperaturen = np.linspace(t_min, t_spitze, 50) + NULLPUNKT_C
    for x in np.linspace(0.1, 0.9, 9).round(1):
        linien["Q"].append((x, _punkte(name, "T", temperaturen, "Q", np.full(50, x))))
    return {k: [(wert, df.dropna()) for wert, df in reihe if len(df.dropna()) > 1] for k, reihe in linien.items()}


def saettigungstabelle(name, groesse, von, bis, schritt):
    """Tabelle über "T" in °C oder "p" in bar"""
    g = grenzen(name)
    unten, oben = (g["t_min"], g["t_krit"]) if groesse == "T" else (g["p_tripel"], g["p_krit"])
    einheit = "°C" if groesse == "T" else "bar"
    if schritt <= 0 or bis < von:
        raise StoffdatenError("„Bis“ muss mindestens so groß wie „Von“ sein und die Schrittweite größer als 0.")
    if von < unten or bis > oben:
        raise StoffdatenError(f"Sättigung gibt es für {name} nur von {_zahl(unten)} bis {_zahl(oben)} {einheit}.")
    anzahl = math.floor((bis - von) / schritt + 1e-9) + 1
    if anzahl > 1000:
        raise StoffdatenError("Die Tabelle hätte mehr als 1000 Zeilen. Wähle eine größere Schrittweite.")
    df = _saettigung(name, groesse, von + schritt * np.arange(anzahl))

    # Reinstoffe haben je Druck eine Siedetemperatur, Gemische wie Luft eine Siede- und eine Tautemperatur
    tabelle = pd.DataFrame()
    for k, titel, einheit in (("T", "Temperatur", "°C"), ("p", "Druck", "bar")):
        if np.allclose(df[k + "1"], df[k + "2"], rtol=1e-4, atol=1e-6):
            tabelle[f"{titel} in {einheit}"] = df[k + "1"]
        else:
            tabelle[f"{titel} (Sieden) in {einheit}"] = df[k + "1"]
            tabelle[f"{titel} (Tau) in {einheit}"] = df[k + "2"]
    if groesse == "p":
        druck = [spalte for spalte in tabelle if spalte.startswith("Druck")]
        tabelle = tabelle[druck + [spalte for spalte in tabelle if spalte not in druck]]
    tabelle["ρ′ in kg/m³"] = df["rho1"]
    tabelle["ρ″ in kg/m³"] = df["rho2"]
    tabelle["v′ in m³/kg"] = 1 / df["rho1"]
    tabelle["v″ in m³/kg"] = 1 / df["rho2"]
    tabelle["h′ in kJ/kg"] = df["h1"]
    tabelle["h″ in kJ/kg"] = df["h2"]
    tabelle["h″ − h′ in kJ/kg"] = df["h2"] - df["h1"]
    tabelle["s′ in kJ/(kg·K)"] = df["s1"]
    tabelle["s″ in kJ/(kg·K)"] = df["s2"]
    return tabelle
