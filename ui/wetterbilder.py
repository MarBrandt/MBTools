"""Anzeige der Wetterdaten: Auswahl der Messgröße und das jeweils passende Diagramm."""
import numpy as np
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

from ui import design
from ui.design import BLAU, GRAU, MONATE, ORANGE, SCHWARZ, STROM

# Spaltennamen im Excel-Download der Wetterdaten
EXPORT_NAMES = {
    "temperature_2m": "Umgebungstemperatur in °C",
    "diffuse_radiation": "Diffusstrahlung in W/m²",
    "direct_radiation": "Direktstrahlung in W/m²",
    "wind_speed_10m": "Windgeschwindigkeit in m/s",
    "relative_humidity_2m": "Relative Luftfeuchte in %",
    "dew_point_2m": "Taupunkt in °C",
    "surface_pressure": "Luftdruck am Boden in hPa",
    "pressure_msl": "Luftdruck auf Meereshöhe in hPa",
    "global_tilted_irradiance": "Globalstrahlung horizontal (GTI 0°) in W/m²",
    "shortwave_radiation": "Globalstrahlung horizontal in W/m²",
    "direct_normal_irradiance": "Direktnormalstrahlung in W/m²",
    "wind_speed_100m": "Windgeschwindigkeit 100 m in m/s",
    "wind_direction_10m": "Windrichtung 10 m in °",
    "wind_direction_100m": "Windrichtung 100 m in °",
    "wind_gusts_10m": "Windböen 10 m in m/s",
    "precipitation": "Niederschlag in mm",
    "rain": "Regen in mm",
    "snowfall": "Neuschnee in cm",
    "snow_depth": "Schneehöhe in m",
    "cloud_cover": "Bewölkung gesamt in %",
    "cloud_cover_low": "Bewölkung tief in %",
    "cloud_cover_mid": "Bewölkung mittel in %",
    "cloud_cover_high": "Bewölkung hoch in %",
    "soil_temperature_0_to_7cm": "Bodentemperatur 0–7 cm in °C",
    "soil_moisture_0_to_7cm": "Bodenfeuchte 0–7 cm in m³/m³",
    "soil_temperature_7_to_28cm": "Bodentemperatur 7–28 cm in °C",
    "soil_moisture_7_to_28cm": "Bodenfeuchte 7–28 cm in m³/m³",
    "soil_temperature_28_to_100cm": "Bodentemperatur 28–100 cm in °C",
    "soil_moisture_28_to_100cm": "Bodenfeuchte 28–100 cm in m³/m³",
    "soil_temperature_100_to_255cm": "Bodentemperatur 100–255 cm in °C",
    "soil_moisture_100_to_255cm": "Bodenfeuchte 100–255 cm in m³/m³",
}

# %% Auswahl: Gruppe -> {Anzeigename: (Open-Meteo-Name, Art, Farbe)}
# Die Art bestimmt Kennzahlen und Diagramme. Neue Messgrößen einfach hier ergänzen.
TIEFEN = {"0–7 cm": "0_to_7cm", "7–28 cm": "7_to_28cm", "28–100 cm": "28_to_100cm", "100–255 cm": "100_to_255cm"}

GROESSEN = {
    "Temperatur": {
        "Umgebungstemperatur": ("temperature_2m", "wert", ORANGE),
        "Taupunkt": ("dew_point_2m", "wert", ORANGE),
    },
    "Strahlung": {
        "Globalstrahlung horizontal": ("shortwave_radiation", "strahlung", STROM),
        "Direktstrahlung horizontal": ("direct_radiation", "strahlung", STROM),
        "Diffusstrahlung horizontal": ("diffuse_radiation", "strahlung", STROM),
        "Direktnormalstrahlung": ("direct_normal_irradiance", "strahlung", STROM),
    },
    "Wind": {
        "Windgeschwindigkeit in 10 m Höhe": ("wind_speed_10m", "wind", BLAU),
        "Windgeschwindigkeit in 100 m Höhe": ("wind_speed_100m", "wind", BLAU),
        "Windrichtung in 10 m Höhe": ("wind_direction_10m", "richtung", BLAU),
        "Windrichtung in 100 m Höhe": ("wind_direction_100m", "richtung", BLAU),
        "Windböen in 10 m Höhe": ("wind_gusts_10m", "wind", BLAU),
    },
    "Niederschlag": {
        "Niederschlag gesamt": ("precipitation", "menge", BLAU),
        "Regen": ("rain", "menge", BLAU),
        "Neuschnee": ("snowfall", "menge", BLAU),
        "Schneehöhe": ("snow_depth", "schneehoehe", BLAU),
    },
    "Bewölkung": {
        "Bewölkung gesamt": ("cloud_cover", "wolken", GRAU),
        "Tiefe Wolken": ("cloud_cover_low", "wolken", GRAU),
        "Mittelhohe Wolken": ("cloud_cover_mid", "wolken", GRAU),
        "Hohe Wolken": ("cloud_cover_high", "wolken", GRAU),
    },
    "Luft": {
        "Relative Luftfeuchte": ("relative_humidity_2m", "wert", BLAU),
        "Luftdruck am Boden": ("surface_pressure", "wert", GRAU),
        "Luftdruck auf Meereshöhe": ("pressure_msl", "wert", GRAU),
    },
    "Boden": {
        **{f"Bodentemperatur {tiefe}": (f"soil_temperature_{name}", "boden", ORANGE) for tiefe, name in TIEFEN.items()},
        **{f"Bodenfeuchte {tiefe}": (f"soil_moisture_{name}", "boden", BLAU) for tiefe, name in TIEFEN.items()},
    },
}

# Windrose
SEKTOREN = ["N", "NNO", "NO", "ONO", "O", "OSO", "SO", "SSO", "S", "SSW", "SW", "WSW", "W", "WNW", "NW", "NNW"]
WINDKLASSEN = [(0, 3, "bis 3 m/s", "#FFF291"), (3, 6, "3 bis 6 m/s", "#FFE520"), (6, 9, "6 bis 9 m/s", "#C7B000"),
               (9, 12, "9 bis 12 m/s", "#7A6B00"), (12, np.inf, "über 12 m/s", SCHWARZ)]
JAHRESZEITEN = {"Winter": (12, 1, 2), "Frühling": (3, 4, 5), "Sommer": (6, 7, 8), "Herbst": (9, 10, 11)}


def sektor(richtung):
    """Nummer des 22,5°-Sektors, 0 = Nord"""
    return (np.floor((richtung + 11.25) / 22.5) % 16).astype(int)


# %% Diagramme

def bild_monate(reihe, einheit, farbe):
    """Monatssummen als Säulen mit Beschriftung"""
    summen = reihe.groupby(reihe.index.month).sum()
    fig = go.Figure(go.Bar(x=MONATE, y=summen, marker=dict(color=farbe, cornerradius=4), width=0.7,
                           text=[design.zahl(wert, stellen=0 if summen.max() >= 20 else 1) for wert in summen],
                           textposition="outside", textfont=dict(color=SCHWARZ), cliponaxis=False,
                           hovertemplate="%{x}: <b>%{y:,.1f} " + einheit + "</b><extra></extra>"))
    design._layout(fig, 340)
    fig.update_yaxes(title=f"Monatssumme in {einheit}")
    return fig


def bild_haeufigkeit(reihe):
    """Stunden im Jahr je Windgeschwindigkeit, Klassen von 1 m/s"""
    stufen = np.arange(0, np.ceil(reihe.max()) + 1.5)
    stunden, _ = np.histogram(reihe.dropna(), bins=stufen)
    klassen = [f"{a:.0f} bis {a + 1:.0f} m/s" for a in stufen[:-1]]
    fig = go.Figure(go.Bar(x=stufen[:-1] + 0.5, y=stunden, width=0.88, marker=dict(color=BLAU, cornerradius=4),
                           customdata=klassen, hovertemplate="%{customdata}<br><b>%{y:,.0f} Stunden</b><extra></extra>"))
    design._layout(fig, 340)
    fig.update_xaxes(title="Windgeschwindigkeit in m/s", range=[0, stufen[-1]])
    fig.update_yaxes(title="Stunden im Jahr")
    return fig


def bild_tiefen(tabelle, spalten, einheit, farbe):
    """Tagesmittel aller Bodentiefen im Vergleich, je tiefer desto dunkler"""
    toene = {ORANGE: ["#F7B58F", "#EA5408", "#99350A", "#3D1503"], BLAU: ["#8CCBEB", "#0088CC", "#005580", "#00202F"]}
    fig = go.Figure()
    for (tiefe, spalte), ton in zip(spalten.items(), toene[farbe]):
        tage = tabelle[spalte].resample("D").mean()
        fig.add_trace(go.Scatter(x=tage.index, y=tage, name=tiefe, mode="lines", line=dict(color=ton, width=2),
                                 hovertemplate="%{y:,.2f} " + einheit))
    design._layout(fig, 340)
    design._zeitachse(fig, tabelle.index)
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(hoverformat="%d.%m.%Y")
    fig.update_yaxes(title=f"Tagesmittel in {einheit}")
    return fig


def _rose(richtung, tempo, legende=True):
    """Balken einer Windrose: Anteil der Stunden je Richtung, gestapelt nach Windgeschwindigkeit"""
    nummer = sektor(richtung)
    for von, bis, name, farbe in WINDKLASSEN:
        anteil = np.bincount(nummer[(tempo >= von) & (tempo < bis)], minlength=16) / len(richtung) * 100
        yield go.Barpolar(r=anteil, theta=np.arange(16) * 22.5, width=20, name=name, legendgroup=name,
                          showlegend=legende, marker=dict(color=farbe, line=dict(color="#FFFFFF", width=1)),
                          customdata=SEKTOREN,
                          hovertemplate="Wind aus %{customdata}, " + name + "<br><b>%{r:.1f} % der Zeit</b><extra></extra>")


def _rosen_achsen(fig, schrift):
    fig.update_polars(
        bgcolor="#FFFFFF",
        angularaxis=dict(direction="clockwise", rotation=90, tickvals=list(range(0, 360, 45)),
                         ticktext=["N", "NO", "O", "SO", "S", "SW", "W", "NW"], gridcolor=design.HELLGRAU,
                         linecolor=design.MITTELGRAU, ticks="", tickfont=dict(size=schrift, color=SCHWARZ)),
        radialaxis=dict(ticksuffix=" %", angle=67.5, tickangle=0, nticks=4, gridcolor=design.HELLGRAU,
                        showline=False, ticks="", tickfont=dict(size=11, color=GRAU)))
    fig.update_layout(legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.08, yanchor="top"))


def bild_windrose(richtung, tempo):
    fig = go.Figure(list(_rose(richtung, tempo)))
    design._layout(fig, 540)
    _rosen_achsen(fig, 15)
    fig.update_layout(margin=dict(t=30, b=60))
    return fig


def bild_jahreszeiten(richtung, tempo):
    fig = make_subplots(rows=2, cols=2, specs=[[{"type": "polar"}] * 2] * 2, vertical_spacing=0.14,
                        horizontal_spacing=0.02, subplot_titles=list(JAHRESZEITEN))
    hoechster = 0
    for i, monate in enumerate(JAHRESZEITEN.values()):
        teil = richtung.index.month.isin(monate)
        hoechster = max(hoechster, np.bincount(sektor(richtung[teil]), minlength=16).max() / teil.sum() * 100)
        for balken in _rose(richtung[teil], tempo[teil], legende=i == 0):
            fig.add_trace(balken, row=i // 2 + 1, col=i % 2 + 1)
    design._layout(fig, 760)
    _rosen_achsen(fig, 12)
    fig.update_polars(radialaxis_range=[0, hoechster * 1.05])    # gleicher Maßstab für alle vier
    fig.update_annotations(font=dict(size=14, color=SCHWARZ), yshift=22)
    fig.update_layout(margin=dict(t=50, b=60))
    return fig


# %% Kennzahlen und Ansichten je Art

def _tage(reihe, grenze, tageswert):
    return float((getattr(reihe.resample("D"), tageswert)() >= grenze).sum())


def _messwert(tabelle, name, spalte, art, farbe):
    reihe = tabelle[spalte]
    einheit = spalte.rsplit(" in ", 1)[1]
    ansichten = {"Verlauf": lambda: design.bild_verlauf(reihe, name, einheit, farbe),
                 "Jahresbild": lambda: design.bild_jahr(reihe, einheit, farbe)}
    mittel, hoch, tief = [(f"{wort} Wert", wert, einheit) for wort, wert in
                          (("Mittlerer", reihe.mean()), ("Höchster", reihe.max()), ("Niedrigster", reihe.min()))]

    if art == "strahlung":
        energie = reihe / 1000      # Stundenmittel in W/m² -> kWh/m² je Stunde
        monat = energie.groupby(energie.index.month).sum().idxmax()
        design.kennzahlen(("Jahressumme", energie.sum(), "kWh/m²"), hoch, ("Sonnigster Monat", MONATE[monat - 1], ""))
        ansichten = {"Jahresbild": ansichten["Jahresbild"],
                     "Monatssummen": lambda: bild_monate(energie, "kWh/m²", farbe),
                     "Verlauf": ansichten["Verlauf"]}
    elif art == "wind":
        design.kennzahlen(mittel, hoch, ("Zeit unter 3 m/s", (reihe < 3).mean() * 100, "%"))
        ansichten = {"Häufigkeit": lambda: bild_haeufigkeit(reihe), **ansichten}
    elif art == "menge":
        design.kennzahlen(("Jahressumme", reihe.sum(), einheit), ("Stärkste Stunde", reihe.max(), einheit),
                          (f"Tage ab 1 {einheit}", design.zahl(_tage(reihe, 1, "sum"), stellen=0), ""))
        ansichten = {"Monatssummen": lambda: bild_monate(reihe, einheit, farbe), **ansichten}
    elif art == "schneehoehe":
        design.kennzahlen(hoch, mittel, ("Tage ab 1 cm Schnee", design.zahl(_tage(reihe, 0.01, "max"), stellen=0), ""))
    elif art == "wolken":
        design.kennzahlen(mittel, ("Klare Zeit, bis 20 %", (reihe <= 20).mean() * 100, "%"),
                          ("Trübe Zeit, ab 80 %", (reihe >= 80).mean() * 100, "%"))
        ansichten = {"Jahresbild": ansichten["Jahresbild"], "Verlauf": ansichten["Verlauf"]}
    else:
        design.kennzahlen(hoch, tief, mittel)
    if art == "boden":
        stamm = spalte.split(" ")[0]     # Bodentemperatur oder Bodenfeuchte
        spalten = {tiefe: f"{stamm} {tiefe} in {einheit}" for tiefe in TIEFEN}
        ansichten["Alle Tiefen"] = lambda: bild_tiefen(tabelle, spalten, einheit, farbe)
    design.diagrammkarte(name, ansichten, key=f"wetter_{spalte}")


def _windrichtung(tabelle, name, spalte_richtung, spalte_tempo):
    daten = tabelle[[spalte_richtung, spalte_tempo]].dropna()
    richtung, tempo = daten[spalte_richtung], daten[spalte_tempo]
    nummer = sektor(richtung)
    stunden = np.bincount(nummer, minlength=16)
    energie = np.bincount(nummer, weights=tempo ** 3, minlength=16)     # Windenergie wächst mit v³
    design.kennzahlen(("Häufigste Richtung", SEKTOREN[stunden.argmax()], ""),
                      ("Anteil dieser Richtung", stunden.max() / len(daten) * 100, "%"),
                      ("Energiereichste Richtung", SEKTOREN[energie.argmax()], ""))
    design.diagrammkarte(name, {"Windrose": lambda: bild_windrose(richtung, tempo),
                                "Jahreszeiten": lambda: bild_jahreszeiten(richtung, tempo)},
                         key=f"wetter_{spalte_richtung}")
    st.caption("Die Balken zeigen, aus welcher Richtung der Wind weht und wie viel Prozent der Zeit. "
               "Die Farben stehen für die Windgeschwindigkeit.")


def anzeigen(tabelle):
    """Auswahl der Messgröße, Kennzahlen und Diagramm. tabelle: Wetterdaten mit den Namen aus EXPORT_NAMES"""
    with design.karte("messgroesse"):
        gruppe = design.umschalter(st.pills, "Wetterdaten", list(GROESSEN), "wetter_gruppe")
        namen = list(GROESSEN[gruppe])
        name = st.selectbox("Messgröße", namen, key=design.eingabe(f"wetter_groesse_{gruppe}", namen[0]))
    parameter, art, farbe = GROESSEN[gruppe][name]
    spalte = EXPORT_NAMES[parameter]
    if tabelle[spalte].isna().all():
        st.info("Für diese Messgröße liefert Open-Meteo an diesem Ort und in diesem Jahr keine Werte.")
    elif art == "richtung":
        _windrichtung(tabelle, name, spalte, EXPORT_NAMES[parameter.replace("direction", "speed")])
    else:
        _messwert(tabelle, name, spalte, art, farbe)
