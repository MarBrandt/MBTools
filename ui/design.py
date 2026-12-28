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
