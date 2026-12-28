"""Aussehen der App: Farben, Seitenkopf, Karten, Kennzahlen und Diagramme."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from plotly.subplots import make_subplots

# %% Farben nach CI

GELB = "#FFE520"
SCHWARZ = "#000000"
GRAU = "#555759"
MITTELGRAU = "#B2B2B2"
HELLGRAU = "#E7E6E7"
STROM = "#FFE524"
STROM_LINIE = "#EBCF00"     # dunkleres Gelb aus dem digitalen Farbspektrum, hebt sich besser von Weiß ab
WAERME = "#990800"
BLAU = "#0088CC"
ORANGE = "#EA5408"

# Farbverläufe der Jahresbilder: dunkel = wenig, hell = viel
VERLAUF = {
    STROM: [[0, SCHWARZ], [1, STROM]],
    WAERME: [[0, SCHWARZ], [0.55, WAERME], [1, "#FFB9A8"]],
    ORANGE: [[0, SCHWARZ], [0.6, ORANGE], [1, "#FFE3D3"]],
    BLAU: [[0, SCHWARZ], [0.55, BLAU], [1, "#D6F0FF"]],
    GRAU: [[0, SCHWARZ], [0.5, GRAU], [1, "#FFFFFF"]],
}

MONATE = ["Jan", "Feb", "Mär", "Apr", "Mai", "Jun", "Jul", "Aug", "Sep", "Okt", "Nov", "Dez"]

CSS = """
<style>
.block-container {padding-top: 2.5rem; max-width: 1500px;}

/* Überschriften: Versalien mit kurzem Strich */
.kopf {display: flex; justify-content: space-between; align-items: flex-start; gap: 2rem; margin-bottom: 1rem;}
.kopf h1 {text-transform: uppercase; padding: 0; line-height: 1.2;}
.kopf h1::after {content: ""; display: block; width: 2.5rem; height: 4px; background: #000; margin: .7rem 0 .8rem;}
.kopf p {max-width: 80ch; margin: 0; color: #555759;}
.kopf img {height: 76px; flex: none;}
h2, h3 {text-transform: uppercase;}

/* weiße Karten auf grauem Grund */
[class*="st-key-karte"], [data-testid="stMetric"] {background: #fff; border-radius: 6px;}
[class*="st-key-karte"] {padding: 1.25rem 1.25rem 1.4rem;}
[data-testid="stMetric"] {padding: .9rem 1.1rem;}
[data-testid="stMetricLabel"] p {color: #555759;}
[data-testid="stMetricValue"] {font-weight: 800; font-size: 1.35rem;}
[data-testid="stLogo"], [data-testid="stSidebarLogo"] {height: 3.4rem; max-width: none; margin-top: .75rem;}

/* Gelb nur für die aktive Seite und die Hauptaktion, immer mit schwarzer Schrift */
[data-testid="stSidebarNavLink"] {border-radius: 4px; padding-top: .45rem; padding-bottom: .45rem;}
[data-testid="stSidebarNavLink"][aria-current="page"],
[data-testid="stSidebarNavLink"][aria-current="page"]:hover {background: #FFE520;}
[data-testid="stSidebarNavLink"] span {color: #000;}
[data-testid="stBaseButton-primary"] {background: #FFE520; border-color: #FFE520; color: #000;}
[data-testid="stBaseButton-primary"] p {font-weight: 700;}
[data-testid="stBaseButton-primary"]:hover,
[data-testid="stBaseButton-primary"]:active {background: #000; border-color: #000; color: #fff;}
[data-testid="stBaseButton-primary"]:disabled {background: #E7E6E7; border-color: #E7E6E7; color: #555759;}

/* Reiter mit GP-JOULE-Symbolen */
[data-testid="stTabs"] [role="tablist"] {gap: 1.75rem;}
[data-testid="stTabs"] [role="tab"] {height: 3.4rem;}
[data-testid="stTabs"] [role="tab"] p {font-size: 1rem; font-weight: 700;}
[data-testid="stTabs"] [role="tab"] img {height: 1.9rem; max-height: none; margin-right: .35rem; vertical-align: middle;}
</style>
"""


# %% Bausteine

def seitenkopf(titel, text, symbol):
    st.markdown(f'<div class="kopf"><div><h1>{titel}</h1><p>{text}</p></div>'
                f'<img src="app/static/symbole/{symbol}.png" alt=""></div>', unsafe_allow_html=True)


def reiter(name, symbol):
    return f"![](app/static/symbole/{symbol}.png) {name}"


def karte(name):
    """Weiße Karte; der Name muss je Seite eindeutig sein."""
    return st.container(key=f"karte_{name}")


def eingabe(key, vorgabe):
    """Eingabefeld mit Vorgabewert, der beim Seitenwechsel erhalten bleibt (siehe main.py)."""
    key = "eingabe_" + key
    st.session_state.setdefault(key, vorgabe)
    return key


def umschalter(element, titel, namen, key, **optionen):
    """Auswahl per Schaltfläche (st.pills oder st.segmented_control), die sich nicht abwählen lässt."""
    key = eingabe(key, namen[0])
    zuletzt = "zuletzt_" + key

    def nicht_leer():
        if st.session_state[key] is None:
            st.session_state[key] = st.session_state.get(zuletzt, namen[0])

    wahl = element(titel, namen, key=key, on_change=nicht_leer, **optionen)
    st.session_state[zuletzt] = wahl
    return wahl


def zahl(wert, einheit="", stellen=2):
    """1234.5 -> 1.234,50"""
    if not np.isfinite(wert):
        return "–"
    text = f"{wert:,.{stellen}f}".translate(str.maketrans(",.", ".,"))
    return f"{text} {einheit}".strip().replace("-", "−")


def kennzahlen(*werte):
    """Je Kennzahl eine Karte: (Bezeichnung, Wert, Einheit); Texte werden unverändert gezeigt"""
    for spalte, (name, wert, einheit) in zip(st.columns(len(werte)), werte):
        spalte.metric(name, wert if isinstance(wert, str) else zahl(wert, einheit))


# %% Diagramme

CONFIG = {"displaylogo": False, "locale": "de",
          "modeBarButtonsToRemove": ["select2d", "lasso2d", "autoScale2d"]}


def _layout(fig, hoehe):
    fig.update_layout(
        height=hoehe, margin=dict(l=10, r=10, t=10, b=10), separators=",.",
        paper_bgcolor="#FFFFFF", plot_bgcolor="#FFFFFF",
        font=dict(family="Nunito Sans, sans-serif", size=13, color=GRAU),
        hoverlabel=dict(bgcolor="#FFFFFF", bordercolor=MITTELGRAU, font=dict(color=SCHWARZ)),
        legend=dict(orientation="h", x=0, y=1.02, yanchor="bottom", font=dict(color=SCHWARZ)),
    )
    fig.update_xaxes(showgrid=False, linecolor=MITTELGRAU, automargin=True)
    fig.update_yaxes(gridcolor=HELLGRAU, zerolinecolor=MITTELGRAU, automargin=True)


def _zeitachse(fig, index):
    monate = pd.date_range(index[0], periods=12, freq="MS")
    fig.update_xaxes(tickvals=monate, ticktext=MONATE, range=[index[0], index[-1]])


def _kurve(reihe, name, einheit, farbe):
    linie = STROM_LINIE if farbe == STROM else farbe
    return go.Scatter(x=reihe.index, y=reihe, name=name, mode="lines",
                      line=dict(color=linie, width=0.5 if farbe == STROM else 1),
                      fill="tozeroy" if farbe == STROM else None, fillcolor=farbe,
                      hovertemplate="%{x|%d.%m.%Y %H:%M}<br><b>%{y:,.2f} " + einheit + "</b><extra></extra>")


def bild_verlauf(reihe, name, einheit, farbe):
    fig = go.Figure(_kurve(reihe, name, einheit, farbe))
    _layout(fig, 340)
    _zeitachse(fig, reihe.index)
    fig.update_yaxes(title=einheit)
    return fig


def bild_jahr(reihe, einheit, farbe):
    """Tage waagerecht, Uhrzeit senkrecht, Farbe = Wert"""
    tage = reihe.index[::24]
    fig = go.Figure(go.Heatmap(
        x=tage, y=list(range(24)), z=reihe.to_numpy(dtype=float).reshape(-1, 24).T, colorscale=VERLAUF[farbe],
        colorbar=dict(thickness=10, outlinewidth=0, title=dict(text=einheit)),
        hovertemplate="%{x|%d.%m.%Y}, %{y} Uhr<br><b>%{z:,.2f} " + einheit + "</b><extra></extra>"))
    _layout(fig, 340)
    _zeitachse(fig, tage)
    fig.update_yaxes(title="Uhrzeit (UTC)", tickvals=[0, 6, 12, 18, 23], showgrid=False)
    return fig


def diagrammkarte(titel, ansichten, key):
    """Karte mit Titel und Umschalter. ansichten: {Name: Funktion, die das Diagramm liefert}, die erste ist Standard."""
    namen = list(ansichten)
    with karte(f"diagramm_{key}"):
        links, rechts = st.columns([1, 1], vertical_alignment="center")
        links.markdown(f"**{titel}**")
        with rechts.container(horizontal=True, horizontal_alignment="right"):
            wahl = umschalter(st.segmented_control, "Ansicht", namen, f"ansicht_{key}", label_visibility="collapsed")
        st.plotly_chart(ansichten[wahl](), width="stretch", theme=None, config=CONFIG, key=f"plot_{key}_{wahl}")


def jahresdiagramm(reihe, name, einheit, farbe, key):
    """Stundenwerte eines Jahres als Verlauf oder als Jahresbild."""
    diagrammkarte(name, {
        "Verlauf": lambda: bild_verlauf(reihe, name, einheit, farbe),
        "Jahresbild": lambda: bild_jahr(reihe, einheit, farbe)}, key)


def lastgaenge(reihen, key):
    """Mehrere Jahresverläufe untereinander: [(Reihe, Name, Einheit, Farbe), ...]"""
    fig = make_subplots(rows=len(reihen), cols=1, shared_xaxes=True, vertical_spacing=0.08)
    for zeile, (reihe, name, einheit, farbe) in enumerate(reihen, start=1):
        fig.add_trace(_kurve(reihe, name, einheit, farbe), row=zeile, col=1)
        fig.update_yaxes(title=f"{name} in {einheit}", row=zeile, col=1)
    _layout(fig, 280 * len(reihen))
    _zeitachse(fig, reihen[0][0].index)
    fig.update_layout(showlegend=False)
    with karte(f"diagramm_{key}"):
        st.plotly_chart(fig, width="stretch", theme=None, config=CONFIG, key=f"plot_{key}")


def leistungskurven(kurven):
    """kurven: DataFrame, Index = Windgeschwindigkeit, je Spalte eine Anlage"""
    fig = go.Figure()
    for (name, reihe), farbe in zip(kurven.items(), [SCHWARZ, ORANGE, BLAU]):
        fig.add_trace(go.Scatter(x=reihe.index, y=reihe * 100, name=name, mode="lines",
                                 line=dict(color=farbe, width=2.5),
                                 hovertemplate="%{y:,.1f} %"))
    _layout(fig, 480)
    fig.update_layout(hovermode="x unified", showlegend=True)
    fig.update_xaxes(title="Windgeschwindigkeit in m/s", hoverformat=",.1f", ticksuffix="")
    fig.update_yaxes(title="Leistung in % der Nennleistung", rangemode="tozero")
    with karte("diagramm_kurven"):
        st.plotly_chart(fig, width="stretch", theme=None, config=CONFIG, key="plot_kurven")


ZUSTANDSGROESSEN = {
    "T": ("Temperatur", "°C", ",.2f"),
    "p": ("Druck", "bar", ",.4~g"),
    "h": ("Enthalpie", "kJ/kg", ",.1f"),
    "s": ("Entropie", "kJ/(kg·K)", ",.4f"),
}


# Isolinien: (Name in der Legende, Einheit, Farbe, Strichart)
ISOLINIEN = {
    "T": ("Temperatur", "°C", ORANGE, "solid"),
    "p": ("Druck", "bar", GRAU, "solid"),
    "vol": ("Spez. Volumen", "m³/kg", BLAU, "dot"),
    "Q": ("Dampfgehalt", "", MITTELGRAU, "solid"),
    "h": ("Enthalpie", "kJ/kg", MITTELGRAU, "dash"),
    "s": ("Entropie", "kJ/(kg·K)", MITTELGRAU, "dash"),
}


def _kurz(wert):
    """0.01 -> 0,01 und 1000.0 -> 1000"""
    return f"{wert:.10g}".replace(".", ",").replace("-", "−")


def _ausschnitt(linie, punkt, x, y):
    """Sichtbarer Bereich: Nassdampfgebiet und Zustandspunkt mit Rand; beim Druck als Zehnerlogarithmus"""
    bereiche = []
    # zusätzlicher Platz oben bzw. rechts für überhitzten Dampf, als Anteil des Nassdampfgebiets
    for groesse, platz in ((x, 0.2), (y, 0.35)):
        werte = np.concatenate([linie[groesse + "1"], linie[groesse + "2"]])
        zustand = punkt[groesse] if punkt else None
        if groesse == "p":
            werte = np.log10(werte)
            zustand = np.log10(zustand) if punkt else None
            platz = 0.15
        unten, oben = werte.min(), werte.max()
        unten, oben = unten - 0.03 * (oben - unten), oben + platz * (oben - unten)
        if punkt:
            rand = 0.08 * (max(oben, zustand) - min(unten, zustand))
            unten, oben = min(unten, zustand - rand), max(oben, zustand + rand)
        bereiche.append((float(unten), float(oben)))
    return bereiche


def _beschriften(fig, linien, bereich_x, bereich_y, frei):
    """Wert an jede Linie schreiben, sofern dort Platz ist. linien: [(x, y, Text, Farbe, Startstelle), ...]"""
    belegt = list(frei)
    for x, y, text, farbe, start in linien:
        u = (np.asarray(x) - bereich_x[0]) / (bereich_x[1] - bereich_x[0])
        v = (np.asarray(y) - bereich_y[0]) / (bereich_y[1] - bereich_y[0])
        innen = np.flatnonzero((u > 0.03) & (u < 0.97) & (v > 0.03) & (v < 0.97))
        if len(innen) < 2:
            continue
        # Stellen nach der sichtbaren Länge der Linie, nicht nach der Zahl der Stützpunkte
        weg = np.concatenate([[0], np.cumsum(np.hypot(np.diff(u[innen]), np.diff(v[innen])))])
        if weg[-1] < 0.06:
            continue
        breite = 0.0075 * len(text) + 0.008
        for anteil in sorted(np.linspace(0.04, 0.96, 24), key=lambda a: abs(a - start)):
            i = innen[np.searchsorted(weg, anteil * weg[-1])]
            if all(abs(u[i] - a) > (breite + b) / 2 or abs(v[i] - c) > 0.045 for a, c, b in belegt):
                belegt.append((u[i], v[i], breite))
                fig.add_annotation(x=x[i], y=y[i], text=text, showarrow=False, bgcolor="#FFFFFF", borderpad=1,
                                   font=dict(size=11, color=farbe))
                break


def zustandsdiagramm(linie, isolinien, punkt, x, y):
    """Zustandsdiagramm mit Isolinien und Zustandspunkt, Druck logarithmisch.

    linie: Siede- und Taulinie mit Spalten wie T1, T2; isolinien: siehe core.stoffdaten; punkt: dict oder None
    """
    (name_x, einheit_x, format_x), (name_y, einheit_y, format_y) = ZUSTANDSGROESSEN[x], ZUSTANDSGROESSEN[y]
    hover = f"{name_x}: %{{x:{format_x}}} {einheit_x}<br>{name_y}: %{{y:{format_y}}} {einheit_y}"
    bereich_x, bereich_y = _ausschnitt(linie, punkt, x, y)

    def achse_y(werte):
        return np.log10(werte) if y == "p" else np.asarray(werte)

    fig = go.Figure()
    texte = []
    for groesse in ("Q", "h", "s", "vol", "p", "T"):
        if groesse in (x, y):
            continue
        name, einheit, farbe, strich = ISOLINIEN[groesse]
        for nr, (wert, df) in enumerate(isolinien[groesse]):
            text = f"{_kurz(wert)} {einheit}".strip()
            fig.add_trace(go.Scatter(
                x=df[x].to_numpy(), y=df[y].to_numpy(), name=name, legendgroup=groesse, showlegend=nr == 0,
                mode="lines", line=dict(color=farbe, width=1, dash=strich),
                hovertemplate=f"<b>{name} {text}</b><br>{hover}<extra></extra>"))
            texte.append((df[x].to_numpy(), achse_y(df[y].to_numpy()), f"x = {text}" if groesse == "Q" else text,
                          GRAU if farbe == MITTELGRAU else farbe, {"Q": 0.3, "vol": 0.7, "T": 0.1 if y == "h" else 0.9}.get(groesse, 0.9)))
    for nr, name, farbe in ((1, "Siedelinie", BLAU), (2, "Taulinie", WAERME)):
        fig.add_trace(go.Scatter(x=linie[f"{x}{nr}"], y=linie[f"{y}{nr}"], name=name, mode="lines",
                                 line=dict(color=farbe, width=3), hovertemplate=f"<b>{name}</b><br>{hover}<extra></extra>"))
    frei = []
    if punkt:
        fig.add_trace(go.Scatter(x=[punkt[x]], y=[punkt[y]], name="Zustand", mode="markers",
                                 marker=dict(color=SCHWARZ, size=14, line=dict(color="#FFFFFF", width=2)),
                                 hovertemplate=f"<b>Zustand</b><br>{hover}<extra></extra>"))
        frei.append(((punkt[x] - bereich_x[0]) / (bereich_x[1] - bereich_x[0]),
                     (float(achse_y(punkt[y])) - bereich_y[0]) / (bereich_y[1] - bereich_y[0]), 0.03))
    # wichtige Linien zuerst beschriften
    _beschriften(fig, texte[::-1], bereich_x, bereich_y, frei)

    _layout(fig, 640)
    fig.update_layout(showlegend=True, hovermode="closest")
    fig.update_xaxes(title=f"{name_x} {x} in {einheit_x}", range=bereich_x, zeroline=False, mirror=True)
    fig.update_yaxes(title=f"{name_y} {y} in {einheit_y}", range=bereich_y, zeroline=False, showgrid=False,
                     linecolor=MITTELGRAU, mirror=True)
    if y == "p":
        fig.update_yaxes(type="log", dtick=1, exponentformat="none", title="Druck p in bar (absolut)")
    return fig
