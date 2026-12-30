"""Gebäudetypen, Baustandards und Nutzerverhalten für die Lastgänge einzelner Gebäude.

Die Vorgaben sind gerundete Richtwerte aus der Ingenieurpraxis, keine Normwerte. Alle sind in der Oberfläche änderbar.
"""
import datetime

import numpy as np
import pandas as pd

ZEITZONE = "Europe/Berlin"
TAGARTEN = ["Werktag", "Samstag", "Sonn- und Feiertag"]

# U-Werte in W/(m²·K), g = Energiedurchlass der Fenster, undicht = Luftwechsel durch Fugen in 1/h,
# bruecken = Wärmebrückenzuschlag in W/(m²·K), wrg = Wärmerückgewinnung der Lüftung in %, 0 = Fensterlüftung
BAUSTANDARDS = {
    "vor 1979, unsaniert": dict(u_wand=1.4, u_dach=0.9, u_boden=1.0, u_fenster=2.8, g=0.75, undicht=0.30,
                                bruecken=0.10, wrg=0),
    "1979 bis 1994": dict(u_wand=0.8, u_dach=0.45, u_boden=0.7, u_fenster=2.7, g=0.75, undicht=0.25,
                          bruecken=0.10, wrg=0),
    "1995 bis 2001": dict(u_wand=0.45, u_dach=0.28, u_boden=0.45, u_fenster=1.7, g=0.65, undicht=0.18,
                          bruecken=0.05, wrg=0),
    "2002 bis 2015": dict(u_wand=0.30, u_dach=0.22, u_boden=0.35, u_fenster=1.3, g=0.60, undicht=0.14,
                          bruecken=0.05, wrg=0),
    "Neubau": dict(u_wand=0.20, u_dach=0.16, u_boden=0.25, u_fenster=0.95, g=0.50, undicht=0.08,
                   bruecken=0.03, wrg=70),
    "Passivhaus": dict(u_wand=0.12, u_dach=0.10, u_boden=0.14, u_fenster=0.75, g=0.50, undicht=0.04,
                       bruecken=0.0, wrg=85),
}

# wirksame Fläche je m² Nutzfläche und Wärmekapazität in kJ/(m²·K) nach ISO 13790, Tabelle 12
BAUSCHWEREN = {"leicht (Holz, Halle)": (2.5, 110), "mittel": (2.5, 165), "schwer (Beton, Mauerwerk)": (3.0, 260)}


# %% Gebäudetypen
# flaeche je Person in m², zeiten: Werktag, Samstag, Sonntag (None = geschlossen), anwesend: größte Anwesenheit in %,
# grund, licht, geraete in W/m², tageslicht: Anteil der Beleuchtung in %, den Tageslicht ersetzen kann,
# luft und luft_ruhe in m³/(h·m²), liter: Warmwasser je Person und Tag bei 60 °C, verluste: Speicher, Zirkulation in %

_WOHNEN = dict(hoehe=2.5, grund=0.9, licht=1.5, geraete=2.8, tageslicht=90, luft=1.0, luft_ruhe=0.7, liter=25,
               kuehlen=False, soll=20.0, absenk=18.0, soll_kuehl=26.0, vorheizen=1, schwere="schwer (Beton, Mauerwerk)",
               sommerlueften=True, ferien=[], waerme_person=70)

TYPEN = {
    "Einfamilienhaus": dict(_WOHNEN, flaeche=140, geschosse=2, fenster=18, je_person=45, verluste=15,
                            verhalten="Familie mit Kindern"),
    "Mehrfamilienhaus": dict(_WOHNEN, flaeche=800, geschosse=4, fenster=20, je_person=35, verluste=35,
                             verhalten="Gemischte Bewohner"),
    "Büro": dict(flaeche=2000, geschosse=4, hoehe=3.0, fenster=40, je_person=15, zeiten=[(7, 18), None, None],
                 anwesend=75, grund=1.5, licht=8.0, geraete=7.0, tageslicht=60, luft=2.5, luft_ruhe=0.0, liter=2,
                 verluste=0, kuehlen=True, soll=21.0, absenk=17.0, soll_kuehl=26.0, vorheizen=2, schwere="mittel",
                 sommerlueften=False, ferien=[1, 52], waerme_person=75),
    "Schule": dict(flaeche=4000, geschosse=3, hoehe=3.2, fenster=30, je_person=8, zeiten=[(7, 16), None, None],
                   anwesend=80, grund=0.5, licht=7.0, geraete=2.0, tageslicht=60, luft=5.0, luft_ruhe=0.0, liter=2,
                   verluste=0, kuehlen=False, soll=20.0, absenk=16.0, soll_kuehl=26.0, vorheizen=2,
                   schwere="schwer (Beton, Mauerwerk)", sommerlueften=True,
                   ferien=[1, 14, 15, 29, 30, 31, 32, 33, 34, 42, 43, 52], waerme_person=70),
    "Hotel": dict(flaeche=3000, geschosse=4, hoehe=2.8, fenster=30, je_person=25, verhalten="Hotelgäste",
                  grund=3.0, licht=5.0, geraete=8.0, tageslicht=40, luft=2.5, luft_ruhe=1.5, liter=50, verluste=35,
                  kuehlen=True, soll=21.0, absenk=19.0, soll_kuehl=25.0, vorheizen=1,
                  schwere="schwer (Beton, Mauerwerk)", sommerlueften=False, ferien=[], waerme_person=70),
    "Einzelhandel": dict(flaeche=1000, geschosse=1, hoehe=4.5, fenster=15, je_person=20, zeiten=[(8, 20), (8, 20), None],
                         anwesend=60, grund=2.0, licht=14.0, geraete=4.0, tageslicht=0, luft=4.0, luft_ruhe=0.0,
                         liter=1, verluste=0, kuehlen=True, soll=20.0, absenk=16.0, soll_kuehl=24.0, vorheizen=2,
                         schwere="mittel", sommerlueften=False, ferien=[], waerme_person=80),
    "Produktion, Halle": dict(flaeche=3000, geschosse=1, hoehe=7.0, fenster=8, je_person=60,
                              zeiten=[(6, 15), None, None], anwesend=90, grund=2.0, licht=8.0, geraete=20.0,
                              tageslicht=20, luft=3.0, luft_ruhe=0.0, liter=10, verluste=20, kuehlen=False, soll=18.0,
                              absenk=14.0, soll_kuehl=26.0, vorheizen=2, schwere="leicht (Holz, Halle)",
                              sommerlueften=True, ferien=[1, 31, 32, 52], waerme_person=110),
    "Leer (eigene Eingaben)": dict(flaeche=1000, geschosse=2, hoehe=3.0, fenster=25, je_person=30,
                                   zeiten=[(8, 17), None, None], anwesend=100, grund=0.0, licht=0.0, geraete=0.0,
                                   tageslicht=0, luft=2.0, luft_ruhe=0.0, liter=0, verluste=0, kuehlen=False,
                                   soll=20.0, absenk=20.0, soll_kuehl=26.0, vorheizen=0, schwere="mittel",
                                   sommerlueften=False, ferien=[], waerme_person=70),
}


# %% Anwesenheit in %, je 24 Stundenwerte in Ortszeit

def _tag(*abschnitte):
    """(Stunden, Wert), ... -> 24 Werte"""
    return [wert for stunden, wert in abschnitte for _ in range(stunden)]


_WOCHENENDE = _tag((9, 100), (2, 85), (7, 60), (2, 75), (4, 90))
_SONNTAG = _tag((10, 100), (2, 85), (6, 65), (2, 85), (4, 100))

VERHALTEN = {
    "Berufstätig, tagsüber außer Haus": [
        _tag((7, 100), (1, 60), (8, 0), (1, 30), (1, 60), (1, 80), (2, 90), (3, 100)), _WOCHENENDE, _SONNTAG],
    "Familie mit Kindern": [
        _tag((7, 100), (1, 75), (5, 30), (1, 50), (3, 70), (1, 85), (6, 100)), _WOCHENENDE, _SONNTAG],
    "Homeoffice": [
        _tag((8, 100), (4, 85), (1, 70), (4, 85), (2, 65), (5, 95)), _WOCHENENDE, _SONNTAG],
    "Ganztags zu Hause": [
        _tag((9, 100), (3, 75), (2, 95), (3, 75), (7, 100)),
        _tag((9, 100), (3, 80), (2, 95), (3, 75), (7, 100)), _SONNTAG],
}
VERHALTEN["Gemischte Bewohner"] = np.mean(list(VERHALTEN.values()), axis=0).round().tolist()
WOHNVERHALTEN = list(VERHALTEN)
VERHALTEN["Hotelgäste"] = [
    _tag((7, 70), (2, 60), (1, 40), (6, 15), (2, 30), (3, 35), (1, 50), (2, 70))] * 3

# Anteil der wachen Personen je Stunde in Wohngebäuden und Hotels
WACH = np.array(_tag((6, 0), (1, 0.6), (15, 1), (1, 0.7), (1, 0.3)))
# Geräte und Kochen in Wohngebäuden, Spitzen mittags und abends
GERAETE_WOHNEN = np.array(_tag((6, 0), (1, 0.6), (1, 1), (1, 0.8), (2, 0.7), (1, 1), (1, 1.4), (1, 1), (3, 0.8),
                               (1, 1.1), (1, 1.5), (1, 1.6), (1, 1.4), (1, 1.2), (1, 0.9), (1, 0.5)))
# Verteilung des Warmwassers über den Tag bei Wohngebäuden und Hotels, Spitzen morgens und abends
ZAPFUNG_WOHNEN = np.array(_tag((5, 0.05), (1, 0.5), (1, 2), (1, 2.5), (1, 1.5), (2, 0.8), (6, 0.6), (1, 1), (1, 1.5),
                               (1, 1.7), (1, 1.4), (1, 1), (1, 0.6), (1, 0.2)))


def aus_betriebszeiten(zeiten, anwesend):
    """zeiten: je Tagart (von, bis) oder None; in der ersten und letzten Stunde ist die Hälfte da"""
    tage = []
    for zeit in zeiten:
        tag = [0.0] * 24
        if zeit and zeit[1] > zeit[0]:
            von, bis = zeit
            for h in range(von, bis):
                rand = bis - von > 3 and bis - von < 24 and h in (von, bis - 1)
                tag[h] = anwesend * (0.5 if rand else 1)
        tage.append(tag)
    return tage


# %% Kalender

def feiertage(jahr):
    """Bundesweite Feiertage"""
    a, b, c = jahr % 19, jahr // 100, jahr % 100       # Ostersonntag nach Meeus, Jones und Butcher
    h = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    k = (32 + 2 * (b % 4) + 2 * (c // 4) - h - c % 4) % 7
    m = (a + 11 * h + 22 * k) // 451
    monat, tag = divmod(h + k - 7 * m + 114, 31)
    ostern = datetime.date(jahr, monat, tag + 1)
    beweglich = [ostern + datetime.timedelta(days=d) for d in (-2, 1, 39, 50)]
    fest = [datetime.date(jahr, *d) for d in ((1, 1), (5, 1), (12, 25), (12, 26))]
    if jahr >= 1990:
        fest.append(datetime.date(jahr, 10, 3))
    return set(beweglich + fest)


def kalender(index_utc):
    """Je Stunde: Ortszeit, Stunde, Monat, Tagart (0, 1, 2 wie TAGARTEN), Kalenderwoche, laufende Tagesnummer"""
    ort = index_utc.tz_localize("UTC").tz_convert(ZEITZONE)
    datum = pd.Series(ort.date)
    frei = set().union(*(feiertage(j) for j in set(ort.year)))
    tagart = np.where(datum.isin(frei) | (ort.dayofweek == 6), 2, np.where(ort.dayofweek == 5, 1, 0))
    return pd.DataFrame({"Ortszeit": ort.tz_localize(None), "stunde": ort.hour, "monat": ort.month, "tagart": tagart,
                         "kw": ort.isocalendar().week.to_numpy(dtype=int), "tag": pd.factorize(datum)[0]})


LASTTAGE = {"Alle Tage": (0, 1, 2), "Werktage": (0,), "Werktage und Samstag": (0, 1), "Samstag, Sonn- und Feiertage": (1, 2)}


def zeitplan(kal, last, ferien):
    """1 in den Stunden, in denen eine eigene Last läuft; Uhrzeit und Monate dürfen über das Ende hinausgehen"""
    def zwischen(wert, von, bis):
        return (wert >= von) & (wert <= bis) if von <= bis else (wert >= von) | (wert <= bis)

    von, bis = last["von"] % 24, last["bis"] % 24
    an = np.ones(len(kal), dtype=bool) if von == bis else zwischen(kal["stunde"], von, (bis - 1) % 24)
    an = an & zwischen(kal["monat"], last["monat_von"], last["monat_bis"]) & kal["tagart"].isin(LASTTAGE[last["tage"]])
    if not last["ferien"]:
        an = an & ~kal["kw"].isin(ferien)
    return np.asarray(an, dtype=float)
