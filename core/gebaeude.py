"""Stündliche Lastgänge für Wärme, Kälte und Strom eines einzelnen Gebäudes.

Raumwärme und Kälte: vereinfachtes Stundenverfahren nach ISO 13790, Anhang C (5 Widerstände, 1 Speicher).
Nur fühlbare Wärme, ein Raumknoten für das ganze Gebäude, keine Sonne auf Wand und Dach.
"""
import numpy as np
import pandas as pd

from core import nutzung

LUFT = 0.34             # Wärmekapazität der Luft in Wh/(m³·K)
WASSER = 1.163 * 50     # Wh je Liter, von 10 auf 60 °C
VENTILATOR = 0.45       # Wh je m³ bei Lüftung mit Wärmerückgewinnung
STROM_ZU_WAERME = 0.9   # Anteil des Stroms, der als Wärme im Raum bleibt
RICHTUNGEN = {"Nord": 0, "Ost": 90, "Süd": 180, "West": 270}
STRAHLUNG = ["direct_normal_irradiance", "diffuse_radiation", "shortwave_radiation"]


class GebaeudeError(Exception):
    """Verständliche Fehlermeldung für die Oberfläche."""


# %% Sonne

def fassadenstrahlung(weather, lat, lon):
    """Strahlung in W/m² auf senkrechte Flächen je Himmelsrichtung, gemittelt über die Stunde ab dem Zeitstempel"""
    if weather[STRAHLUNG].isna().any().any():
        raise GebaeudeError("In den Wetterdaten fehlen Strahlungswerte. Bitte ein anderes Jahr wählen.")
    # Open-Meteo gibt das Mittel der vorangegangenen Stunde an
    direkt, diffus, gesamt = (weather[s].shift(-1, fill_value=0).to_numpy(dtype=float) for s in STRAHLUNG)
    mitte = weather.index + pd.Timedelta(minutes=30)
    winkel = 2 * np.pi * (mitte.dayofyear - 1 + (mitte.hour - 12) / 24) / 365       # Näherung nach Spencer
    deklination = (0.006918 - 0.399912 * np.cos(winkel) + 0.070257 * np.sin(winkel) - 0.006758 * np.cos(2 * winkel)
                   + 0.000907 * np.sin(2 * winkel) - 0.002697 * np.cos(3 * winkel) + 0.00148 * np.sin(3 * winkel))
    zeitgleichung = 229.18 * (0.000075 + 0.001868 * np.cos(winkel) - 0.032077 * np.sin(winkel)
                              - 0.014615 * np.cos(2 * winkel) - 0.040849 * np.sin(2 * winkel))      # Minuten
    sonnenzeit = mitte.hour + mitte.minute / 60 + lon / 15 + zeitgleichung / 60
    stundenwinkel = np.radians(15 * (sonnenzeit - 12))
    breite = np.radians(lat)
    sued = np.cos(deklination) * np.cos(stundenwinkel) * np.sin(breite) - np.sin(deklination) * np.cos(breite)
    west = np.cos(deklination) * np.sin(stundenwinkel)
    ergebnis = {}
    for name, azimut in RICHTUNGEN.items():
        a = np.radians(azimut - 180)
        einfall = np.clip(sued * np.cos(a) + west * np.sin(a), 0, 1)
        ergebnis[name] = np.asarray(direkt * einfall + 0.5 * diffus + 0.5 * 0.2 * gesamt)
    return ergebnis


# %% Hülle

def huelle(g):
    """Flächen in m² und Leitwerte in W/K aus Nutzfläche, Geschossen und U-Werten"""
    grund = g["flaeche"] / 0.85 / g["geschosse"]        # Nutzfläche ist rund 85 % der Bruttofläche
    kurz = np.sqrt(grund / 1.5)                         # Grundriss mit Seitenverhältnis 1,5 zu 1
    lang = 1.5 * kurz
    hoehe = g["geschosse"] * (g["hoehe"] + 0.3)
    laengs = ("Süd", "Nord") if g["ausrichtung"] == "Süd und Nord" else ("Ost", "West")
    quer = ("Ost", "West") if g["ausrichtung"] == "Süd und Nord" else ("Süd", "Nord")
    fassade = {laengs[0]: lang * hoehe, laengs[1]: lang * hoehe,
               quer[0]: kurz * hoehe * (g["angebaut"] < 1), quer[1]: kurz * hoehe * (g["angebaut"] < 2)}
    fenster = {r: a * g["fenster"] / 100 for r, a in fassade.items()}
    a_fenster = sum(fenster.values())
    a_wand = sum(fassade.values()) - a_fenster
    h_fenster = a_fenster * g["u_fenster"]
    # Boden an Erdreich: Faktor 0,6
    h_opak = (a_wand * g["u_wand"] + grund * g["u_dach"] + 0.6 * grund * g["u_boden"]
              + g["bruecken"] * (a_wand + a_fenster + 2 * grund))
    return dict(fenster=fenster, h_fenster=h_fenster, h_opak=h_opak, volumen=g["flaeche"] * g["hoehe"])


def heizlast(g):
    """Heizlast in kW bei Norm-Außentemperatur, ohne innere Wärme und Sonne"""
    h = huelle(g)
    luft = h["volumen"] * g["undicht"] + g["flaeche"] * max(g["luft"], g["luft_ruhe"]) * (1 - g["wrg"] / 100)
    return (h["h_fenster"] + h["h_opak"] + LUFT * luft) * max(g["soll"] - g["norm_aussen"], 0) / 1000


# %% Nutzung

def _schwankung(zufall, sigma, tage):
    """Zufallsfaktoren je Stunde mit Mittelwert 1, dazu bessere und schlechtere Tage"""
    def faktor(s, anzahl):
        return zufall.gamma(1 / s**2, s**2, anzahl)
    return faktor(sigma, len(tage)) * faktor(sigma / 3, tage.max() + 1)[tage]


def _nutzung(g, weather, kal):
    """Anwesenheit, Betrieb, Strom und Warmwasser je Stunde, Leistungen in W"""
    stunde, tag = kal["stunde"].to_numpy(), kal["tag"].to_numpy()
    offen = ~kal["kw"].isin(g["ferien"]).to_numpy()
    da = np.array(g["anwesenheit"], dtype=float)[kal["tagart"].to_numpy(), stunde] / 100 * offen
    wach = nutzung.WACH[stunde] if g["wohnen"] else np.ones(len(da))
    betrieb = (da > 0.05) & (wach >= 0.5)

    # Licht und Geräte beziehen sich auf die volle Belegung des Gebäudetyps
    voll = max(np.max(g["anwesenheit"]) / 100, 0.01)
    aktiv = da * wach / voll
    hell = np.clip(weather["shortwave_radiation"].shift(-1, fill_value=0).to_numpy(dtype=float) / 200, 0, 1)
    flaeche = g["flaeche"]
    geraete = da / voll * nutzung.GERAETE_WOHNEN[stunde] if g["wohnen"] else aktiv
    zapfung = da * nutzung.ZAPFUNG_WOHNEN[stunde] if g["wohnen"] else da
    licht = aktiv * (1 - g["tageslicht"] / 100 * hell)

    if g["zufall"]:
        zufall = np.random.default_rng(int(g["variante"]))
        personen = max(g["personen"] * g["anzahl"], 1)      # je mehr Menschen, desto gleichmäßiger
        geraete_neu = geraete * _schwankung(zufall, min(1.2 / np.sqrt(personen), 0.8), tag)
        zapfung_neu = zapfung * _schwankung(zufall, min(2 / np.sqrt(personen), 1), tag)
        # der Jahresbedarf bleibt gleich
        geraete = geraete_neu * geraete.sum() / max(geraete_neu.sum(), 1e-9)
        schwankung_ww = zapfung_neu, zapfung
    else:
        schwankung_ww = zapfung, zapfung

    # Warmwasser: Tagesmenge nach der größten Anwesenheit des Tages, verteilt nach dem Zapfprofil
    neu, glatt = schwankung_ww
    tagessumme = np.bincount(tag, glatt)[tag]
    groesste = pd.Series(da).groupby(tag).transform("max").to_numpy()
    menge = g["personen"] * g["liter"] * groesste
    warmwasser = np.divide(menge * neu, tagessumme, out=np.zeros(len(da)), where=tagessumme > 0) * WASSER
    if g["zufall"] and warmwasser.sum() > 0:
        soll = (np.divide(menge * glatt, tagessumme, out=np.zeros(len(da)), where=tagessumme > 0) * WASSER).sum()
        warmwasser *= soll / warmwasser.sum()
    warmwasser = warmwasser + warmwasser.mean() * g["verluste"] / 100

    luft = flaeche * np.where(betrieb, g["luft"], g["luft_ruhe"])
    strom = {"Grundlast": np.full(len(da), g["grund"] * flaeche, dtype=float),
             "Beleuchtung": g["licht"] * flaeche * licht,
             "Geräte": g["geraete"] * flaeche * geraete,
             "Lüftung": luft * VENTILATOR * (g["wrg"] > 0)}
    personenwaerme = g["personen"] * da * g["waerme_person"] * np.where(wach >= 0.5, 1, 0.8)
    return da, betrieb, luft, strom, personenwaerme, warmwasser


# %% Gebäudemodell

def _raumwaerme(g, aussen, sonne, innen, luft, betrieb):
    """Heiz- und Kühlleistung in W und Raumtemperatur in °C je Stunde"""
    h = huelle(g)
    flaeche = float(g["flaeche"])
    je_m2, kapazitaet = nutzung.BAUSCHWEREN[g["schwere"]]
    a_m, a_t, c_m = je_m2 * flaeche, 4.5 * flaeche, kapazitaet * 1000 * flaeche / 3600
    h_ms, h_is, h_w = 9.1 * a_m, 3.45 * a_t, h["h_fenster"]
    h_em = 1 / (1 / max(h["h_opak"], 1e-6) - 1 / h_ms)
    if h_em <= 0:
        raise GebaeudeError("Die Hülle verliert mehr Wärme, als das Verfahren abbilden kann. Bitte U-Werte und "
                            "Geometrie prüfen.")
    fugen = max(h["volumen"] * g["undicht"], 0.01 * h["volumen"])
    rest = 1 - g["wrg"] / 100

    # vor Betriebsbeginn wird schon geheizt; der Jahresanfang schließt an das Jahresende an
    komfort = betrieb.copy()
    for stunden in range(1, int(g["vorheizen"]) + 1):
        komfort |= np.roll(betrieb, -stunden)
    soll_heiz = np.where(komfort, g["soll"], min(g["absenk"], g["soll"]))
    heizen_erlaubt = pd.Series(aussen).rolling(24, min_periods=1).mean().to_numpy() < g["heizgrenze"]
    max_heiz = heizlast(g) * 1000 * (1 + g["reserve"] / 100)
    max_kuehl = g["max_kuehl"] * flaeche if g["kuehlen"] else 0.0

    phi_ia = 0.5 * innen
    rest_waerme = 0.5 * innen + sonne
    phi_m = a_m / a_t * rest_waerme
    phi_st = (1 - a_m / a_t - h_w / (9.1 * a_t)) * rest_waerme

    n = len(aussen)
    leistung, temperatur = np.zeros(n), np.zeros(n)
    daten = list(zip(aussen.tolist(), phi_ia.tolist(), phi_m.tolist(), phi_st.tolist(), luft.tolist(),
                     soll_heiz.tolist(), heizen_erlaubt.tolist(), betrieb.tolist()))
    t_m, t_luft = float(g["soll"]), float(g["soll"])
    # drei Wochen Vorlauf mit dem Wetter vom Jahresende, damit der Speicher eingeschwungen ist
    for i in list(range(n - 504, n)) + list(range(n)):
        te, p_ia, p_m, p_st, v_luft, t_heiz, erlaubt, offen = daten[i]
        volumenstrom = fugen + v_luft * rest
        if t_luft > 23.5 and te < t_luft - 1:           # kühle Außenluft nutzen
            volumenstrom = fugen + v_luft               # Wärmerückgewinnung umgehen
            if g["sommerlueften"]:
                volumenstrom += 2 * h["volumen"]        # Fenster auf: zusätzlich zweifacher Luftwechsel
        h_ve = LUFT * volumenstrom
        h1 = 1 / (1 / h_ve + 1 / h_is)
        h2 = h1 + h_w
        h3 = 1 / (1 / h2 + 1 / h_ms)
        halb = 0.5 * (h3 + h_em)

        def schritt(phi):
            zuluft = te + (p_ia + phi) / h_ve
            gesamt = p_m + h_em * te + h3 * (p_st + h_w * te + h1 * zuluft) / h2
            neu = (t_m * (c_m - halb) + gesamt) / (c_m + halb)
            t_s = (h_ms * 0.5 * (t_m + neu) + p_st + h_w * te + h1 * zuluft) / (h_ms + h_w + h1)
            return neu, (h_is * t_s + h_ve * te + p_ia + phi) / (h_is + h_ve)

        phi = 0.0
        neu, t_luft = schritt(0.0)
        ziel = None
        if t_luft < t_heiz and erlaubt:
            ziel = t_heiz
        elif max_kuehl and offen and t_luft > g["soll_kuehl"]:
            ziel = g["soll_kuehl"]
        if ziel is not None:                            # das Modell ist linear in der Leistung
            probe = 10 * flaeche
            phi = probe * (ziel - t_luft) / (schritt(probe)[1] - t_luft)
            phi = min(max(phi, -max_kuehl), max_heiz)
            neu, t_luft = schritt(phi)
        t_m = neu
        leistung[i], temperatur[i] = phi, t_luft
    return np.maximum(leistung, 0), np.maximum(-leistung, 0), temperatur, soll_heiz


# %% Gesamtes Gebäude

SPARTEN = {"Wärme": ["Raumwärme", "Warmwasser", "Eigene Wärmelasten"],
           "Kälte": ["Raumkühlung", "Eigene Kältelasten"],
           "Strom": ["Grundlast", "Beleuchtung", "Geräte", "Lüftung", "Eigene Stromlasten"]}


def _faktor(name, ziel, modell, eigene):
    """Faktor, mit dem die berechneten Anteile den bekannten Jahresverbrauch (kWh) treffen"""
    if not ziel:
        return 1.0
    if ziel < eigene:
        raise GebaeudeError(f"{name}: Die eigenen Lasten sind mit {eigene:,.0f} kWh größer als der bekannte "
                            "Jahresverbrauch.".replace(",", "."))
    if modell <= 0:
        raise GebaeudeError(f"{name}: Das Modell ergibt keinen Bedarf, der sich an den Verbrauch anpassen lässt.")
    return (ziel - eigene) / modell


def lastgaenge(g, weather, lat, lon):
    """g: Eingaben (siehe views/einzelgebaeude.py). Rückgabe: (Stundenwerte in kW, Kennwerte) für alle gleichen Gebäude"""
    kal = nutzung.kalender(weather.index)
    aussen = weather["temperature_2m"].to_numpy(dtype=float)
    da, betrieb, luft, strom, personenwaerme, warmwasser = _nutzung(g, weather, kal)

    eigene = {s: np.zeros(len(kal)) for s in SPARTEN}
    eigene_waerme = np.zeros(len(kal))
    for last in g["lasten"]:
        verlauf = 1000 * last["leistung"] * nutzung.zeitplan(kal, last, g["ferien"])
        eigene[last["sparte"]] += verlauf
        if last["sparte"] == "Strom":
            eigene_waerme += verlauf * last["raumwaerme"] / 100

    # Strom zuerst anpassen, denn er heizt das Gebäude mit
    faktoren = {"Strom": _faktor("Strom", g["ziel_strom"], sum(s.sum() for s in strom.values()) / 1000,
                                 eigene["Strom"].sum() / 1000)}
    strom = {name: reihe * faktoren["Strom"] for name, reihe in strom.items()}
    innen = (personenwaerme + eigene_waerme
             + STROM_ZU_WAERME * (strom["Grundlast"] + strom["Beleuchtung"] + strom["Geräte"]))

    sonne = np.zeros(len(kal))
    fenster = huelle(g)["fenster"]
    for richtung, strahlung in fassadenstrahlung(weather, lat, lon).items():
        # Rahmen 0,7, schräger Einfall 0,9, Verschattung durch Umgebung 0,8
        gewinn = 0.7 * 0.9 * 0.8 * g["g"] * fenster[richtung] * strahlung
        if g["sonnenschutz"]:
            gewinn = np.where((strahlung > 300) & (aussen > 15), 0.3 * gewinn, gewinn)
        sonne += gewinn

    heizen, kuehlen, temperatur, soll = _raumwaerme(g, aussen, sonne, innen, luft, betrieb)
    faktoren["Wärme"] = _faktor("Wärme", g["ziel_waerme"], (heizen.sum() + warmwasser.sum()) / 1000,
                                eigene["Wärme"].sum() / 1000)
    faktoren["Kälte"] = _faktor("Kälte", g["ziel_kaelte"], kuehlen.sum() / 1000, eigene["Kälte"].sum() / 1000)

    df = pd.DataFrame({"Raumwärme": heizen * faktoren["Wärme"], "Warmwasser": warmwasser * faktoren["Wärme"],
                       "Eigene Wärmelasten": eigene["Wärme"], "Raumkühlung": kuehlen * faktoren["Kälte"],
                       "Eigene Kältelasten": eigene["Kälte"], **strom, "Eigene Stromlasten": eigene["Strom"]})
    df = df * g["anzahl"] / 1000
    for sparte, teile in SPARTEN.items():
        df[sparte] = df[teile].sum(axis=1)
    df["Raumtemperatur"] = temperatur
    df["Anwesenheit"] = 100 * da
    df.index = weather.index
    kennwerte = dict(faktoren=faktoren, heizlast=heizlast(g) * g["anzahl"],
                     zu_kalt=int(((temperatur < soll - 1) & betrieb & (heizen > 0)).sum()),
                     zu_warm=int(((temperatur > 26.5) & betrieb).sum()))
    return df, kennwerte
