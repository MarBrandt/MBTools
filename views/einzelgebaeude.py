"""Lastgänge einzelner Gebäude aus Gebäudemodell und Nutzerverhalten, Bereich der Seite Lastprofile."""
import pandas as pd
import streamlit as st

from core import gebaeude, nutzung
from core.gebaeude import SPARTEN, GebaeudeError
from core.nutzung import BAUSCHWEREN, BAUSTANDARDS, LASTTAGE, TAGARTEN, TYPEN, VERHALTEN, WOHNVERHALTEN
from ui import common, design
from ui.design import zahl

GESCHLOSSEN = (8, 13)       # Vorschlag für die Uhrzeit, wenn der Tag laut Gebäudetyp geschlossen ist
MONATSWAHL = list(range(1, 13))
ANGEBAUT = ["freistehend", "einseitig angebaut", "beidseitig angebaut"]
GANZE = {"flaeche", "geschosse", "fenster", "anwesend", "tageslicht", "verluste", "wrg", "vorheizen", "liter",
         "waerme_person"}


@st.cache_data(max_entries=60, show_spinner="Berechne Lastgänge ...")
def berechnen(g, ort, _weather):
    return gebaeude.lastgaenge(g, _weather, ort.lat, ort.lon)


# %% Vorgaben je Gebäude: jedes Feld hat den Schlüssel eg_<Nummer>_<Feld>

def _key(nr, feld):
    return f"eg_{nr}_{feld}"


def _setzen(nr, **werte):
    for feld, wert in werte.items():
        st.session_state["eingabe_" + _key(nr, feld)] = wert


def _typ_vorgaben(typ):
    t = TYPEN[typ]
    werte = {feld: int(wert) if feld in GANZE else wert for feld, wert in t.items()
             if feld not in ("je_person", "zeiten", "verhalten")}
    werte["personen"] = max(1, round(t["flaeche"] / t["je_person"]))
    werte["verhalten"] = t.get("verhalten", WOHNVERHALTEN[0])
    werte.setdefault("anwesend", 100)
    for i, zeit in enumerate(t.get("zeiten", [None] * 3)):
        werte[f"offen_{i}"] = zeit is not None
        werte[f"zeit_{i}"] = zeit or GESCHLOSSEN
    werte["eigene_stunden"] = False
    return werte


def _typ_gewaehlt(nr):
    _setzen(nr, **_typ_vorgaben(st.session_state["eingabe_" + _key(nr, "typ")]))
    _vorlage_gewaehlt(nr)


def _standard_gewaehlt(nr):
    _setzen(nr, **BAUSTANDARDS[st.session_state["eingabe_" + _key(nr, "standard")]])


def _flaeche_gewaehlt(nr):
    typ = TYPEN[st.session_state["eingabe_" + _key(nr, "typ")]]
    _setzen(nr, personen=max(1, round(st.session_state["eingabe_" + _key(nr, "flaeche")] / typ["je_person"])))


def _vorlage_gewaehlt(nr):
    """Eigene Stundenwerte verwerfen, damit die Tabelle wieder mit der Vorlage beginnt"""
    st.session_state.pop(f"egtab_{nr}_stunden", None)
    st.session_state[f"egtab_{nr}_stunden_version"] = st.session_state.get(f"egtab_{nr}_stunden_version", 0) + 1


def _anlegen():
    nr = max(st.session_state.get("eg_nummern", [0]), default=0) + 1
    st.session_state["eg_nummern"] = st.session_state.get("eg_nummern", []) + [nr]
    typ, standard = "Einfamilienhaus", "2002 bis 2015"
    _setzen(nr, typ=typ, standard=standard, name=f"Gebäude {nr}", anzahl=1, **_typ_vorgaben(typ),
            **BAUSTANDARDS[standard])
    st.session_state["eingabe_eg_wahl"] = nr


def _entfernen(nr):
    nummern = [n for n in st.session_state["eg_nummern"] if n != nr]
    st.session_state["eg_nummern"] = nummern
    st.session_state["eg_daten"].pop(nr, None)
    st.session_state["eingabe_eg_wahl"] = nummern[0]
    for key in list(st.session_state):
        if key.startswith((f"eingabe_eg_{nr}_", f"egtab_{nr}_")):
            del st.session_state[key]


# %% Eingaben

def _feld(element, titel, nr, feld, vorgabe=0, **optionen):
    """Zahlenfeld; ganze Zahlen, wenn die Vorgabe eine ganze Zahl ist"""
    key = design.eingabe(_key(nr, feld), vorgabe)
    if isinstance(st.session_state[key], float):
        optionen = {"step": 0.1, "format": "%.1f", "min_value": 0.0, **optionen}
    else:
        optionen = {"step": 1, "min_value": 0, **optionen}
    return element.number_input(titel, key=key, **optionen)


def _tabelle(name, vorgabe, **optionen):
    """Bearbeitbare Tabelle, die beim Seitenwechsel erhalten bleibt. Streamlit erlaubt dafür kein design.eingabe."""
    key = f"{name}_feld_{st.session_state.get(name + '_version', 0)}"
    if key not in st.session_state or name not in st.session_state:
        basis = st.session_state.get(name, vorgabe)
        # ohne fortlaufenden Index müsste man bei neuen Zeilen eine Nummer eintragen
        st.session_state[name + "_basis"] = basis.reset_index(drop=True) if "num_rows" in optionen else basis
    st.session_state[name] = st.data_editor(st.session_state[name + "_basis"], key=key, width="stretch", **optionen)
    return st.session_state[name]


def _gebaeude(nr):
    g = {}
    with design.karte("eg_gebaeude"):
        st.subheader("Gebäude")
        links, rechts = st.columns([2, 1])
        g["name"] = links.text_input("Name", key=design.eingabe(_key(nr, "name"), f"Gebäude {nr}"))
        g["anzahl"] = _feld(rechts, "Anzahl", nr, "anzahl", 1, min_value=1,
                            help="Gleiche Gebäude mit gleicher Nutzung. Die Lasten werden addiert.")
        g["typ"] = st.selectbox("Gebäudetyp", list(TYPEN), key=design.eingabe(_key(nr, "typ"), list(TYPEN)[0]),
                                on_change=_typ_gewaehlt, args=(nr,),
                                help="Ein neuer Typ setzt Größe, Nutzung und Verbraucher auf seine Richtwerte.")
        g["standard"] = st.selectbox("Baustandard", list(BAUSTANDARDS), on_change=_standard_gewaehlt, args=(nr,),
                                     key=design.eingabe(_key(nr, "standard"), "2002 bis 2015"),
                                     help="Setzt U-Werte, Dichtheit und Wärmerückgewinnung auf Richtwerte.")
        links, rechts = st.columns(2)
        g["flaeche"] = _feld(links, "Beheizte Nutzfläche in m²", nr, "flaeche", min_value=10, step=10,
                             on_change=_flaeche_gewaehlt, args=(nr,))
        g["geschosse"] = _feld(rechts, "Geschosse", nr, "geschosse", min_value=1)
        with st.expander("Hülle und Geometrie"):
            links, rechts = st.columns(2)
            g["hoehe"] = _feld(links, "Raumhöhe in m", nr, "hoehe", min_value=2.0)
            g["fenster"] = _feld(rechts, "Fensteranteil der Fassade in %", nr, "fenster", max_value=95)
            for i, (feld, titel) in enumerate((("u_wand", "Außenwand"), ("u_dach", "Dach"), ("u_boden", "Boden"),
                                               ("u_fenster", "Fenster"))):
                g[feld] = _feld((links, rechts)[i % 2], f"U-Wert {titel} in W/(m²·K)", nr, feld, step=0.05,
                                format="%.2f", min_value=0.05, max_value=6.0)
            g["g"] = _feld(links, "g-Wert der Fenster", nr, "g", step=0.05, format="%.2f", max_value=1.0)
            g["bruecken"] = _feld(rechts, "Wärmebrücken in W/(m²·K)", nr, "bruecken", step=0.01, format="%.2f")
            g["undicht"] = _feld(links, "Luftwechsel durch Fugen in 1/h", nr, "undicht", step=0.02, format="%.2f")
            g["schwere"] = rechts.selectbox("Bauschwere", list(BAUSCHWEREN),
                                            key=design.eingabe(_key(nr, "schwere"), "mittel"))
            g["ausrichtung"] = links.selectbox("Lange Fassaden nach", ["Süd und Nord", "Ost und West"],
                                               key=design.eingabe(_key(nr, "ausrichtung"), "Süd und Nord"))
            g["angebaut"] = ANGEBAUT.index(rechts.selectbox(
                "Bauweise", ANGEBAUT, key=design.eingabe(_key(nr, "angebaut"), ANGEBAUT[0])))
            g["sonnenschutz"] = st.toggle("Außenliegender Sonnenschutz",
                                          key=design.eingabe(_key(nr, "sonnenschutz"), True),
                                          help="Schließt über 15 °C Außentemperatur ab 300 W/m² auf der Fassade und "
                                               "hält dann 70 % der Sonnenwärme ab.")
    return g


def _verhalten(nr, typ):
    g = {"wohnen": "verhalten" in TYPEN[typ]}
    with design.karte("eg_verhalten"):
        st.subheader("Nutzerverhalten")
        links, rechts = st.columns(2)
        g["personen"] = _feld(links, "Personen im Gebäude", nr, "personen",
                              help="Bei voller Belegung. Folgt der Fläche, bis du den Wert änderst.")
        if g["wohnen"]:
            auswahl = ["Hotelgäste"] if typ == "Hotel" else WOHNVERHALTEN
            key = design.eingabe(_key(nr, "verhalten"), auswahl[0])
            verhalten = rechts.selectbox("Verhalten", auswahl, key=key, on_change=_vorlage_gewaehlt, args=(nr,))
            anwesenheit = VERHALTEN[verhalten]
        else:
            anwesend = _feld(rechts, "Anwesend im Betrieb in %", nr, "anwesend", 100, max_value=100, step=5,
                             on_change=_vorlage_gewaehlt, args=(nr,))
            zeiten = []
            st.caption("Betriebszeiten")
            for i, tag in enumerate(TAGARTEN):
                links, rechts = st.columns([1, 1.6], vertical_alignment="center")
                offen = links.toggle(tag, key=design.eingabe(_key(nr, f"offen_{i}"), i == 0),
                                     on_change=_vorlage_gewaehlt, args=(nr,))
                zeit = rechts.slider(f"Uhrzeit {tag}", 0, 24, key=design.eingabe(_key(nr, f"zeit_{i}"), GESCHLOSSEN),
                                     disabled=not offen, label_visibility="collapsed", on_change=_vorlage_gewaehlt,
                                     args=(nr,))
                zeiten.append(zeit if offen else None)
            anwesenheit = nutzung.aus_betriebszeiten(zeiten, anwesend)

        if st.toggle("Eigene Stundenwerte", key=design.eingabe(_key(nr, "eigene_stunden"), False),
                     help="Anwesenheit je Stunde selbst eintragen, zum Beispiel für Nachtschichten. Die Tabelle "
                          "beginnt mit der gewählten Vorlage; eine neue Vorlage ersetzt deine Werte."):
            vorlage = pd.DataFrame(dict(zip(TAGARTEN, [[float(w) for w in tag] for tag in anwesenheit])),
                                   index=pd.Index([f"{h}–{h + 1} Uhr" for h in range(24)], name="Ortszeit"))
            werte = _tabelle(f"egtab_{nr}_stunden", vorlage, height=250, column_config={
                tag: st.column_config.NumberColumn(tag, min_value=0, max_value=100, step=1, format="%d %%")
                for tag in TAGARTEN})
            anwesenheit = [werte[tag].fillna(0).tolist() for tag in TAGARTEN]
        g["anwesenheit"] = anwesenheit
        st.plotly_chart(design.bild_tagesgang(dict(zip(TAGARTEN, anwesenheit)), "Anwesenheit in %"), width="stretch",
                        theme=None, config=design.CONFIG, key="plot_eg_anwesenheit")
        g["ferien"] = st.multiselect("Kalenderwochen ohne Nutzung", list(range(1, 54)), placeholder="keine",
                                     key=design.eingabe(_key(nr, "ferien"), []),
                                     help="Urlaub, Schul- oder Betriebsferien: Niemand ist da, geheizt wird auf die "
                                          "Absenktemperatur. Schulferien sind nur grob vorbelegt.")
        with st.expander("Raumtemperatur, Lüftung und Warmwasser"):
            links, rechts = st.columns(2)
            g["soll"] = _feld(links, "Raumtemperatur in °C", nr, "soll", step=0.5, min_value=5.0, max_value=30.0)
            g["absenk"] = _feld(rechts, "Nachts und abwesend in °C", nr, "absenk", step=0.5, min_value=5.0,
                                max_value=30.0, help="Gleicher Wert wie die Raumtemperatur = keine Absenkung")
            g["vorheizen"] = _feld(links, "Vorheizen in Stunden", nr, "vorheizen", max_value=12)
            g["sommerlueften"] = rechts.toggle("Lüften an warmen Tagen",
                                               key=design.eingabe(_key(nr, "sommerlueften"), True),
                                               help="Über 23,5 °C Raumtemperatur werden die Fenster geöffnet, solange "
                                                    "es draußen kühler ist.")
            g["luft"] = _feld(links, "Außenluft im Betrieb in m³/(h·m²)", nr, "luft")
            g["luft_ruhe"] = _feld(rechts, "Außenluft sonst in m³/(h·m²)", nr, "luft_ruhe")
            g["wrg"] = _feld(links, "Wärmerückgewinnung in %", nr, "wrg", max_value=95, step=5,
                             help="0 = Fensterlüftung. Sonst wird auch der Strom der Ventilatoren berechnet.")
            g["waerme_person"] = _feld(rechts, "Wärme je Person in W", nr, "waerme_person", 70, step=5)
            g["liter"] = _feld(links, "Warmwasser in l je Person und Tag", nr, "liter", help="Bei 60 °C")
            g["verluste"] = _feld(rechts, "Speicher- und Zirkulationsverluste in %", nr, "verluste", max_value=200,
                                  step=5)
    return g


LEERE_LASTEN = pd.DataFrame({
    "Name": pd.Series(dtype=str), "Sparte": pd.Series(dtype=str), "kW": pd.Series(dtype=float),
    "von": pd.Series(dtype=float), "bis": pd.Series(dtype=float), "Tage": pd.Series(dtype=str),
    "ab Monat": pd.Series(dtype=float), "bis Monat": pd.Series(dtype=float), "Ferien": pd.Series(dtype=bool),
    "Raumwärme": pd.Series(dtype=float)}, index=pd.RangeIndex(0))


def _eigene_lasten(nr):
    spalte = st.column_config
    df = _tabelle(f"egtab_{nr}_lasten", LEERE_LASTEN, num_rows="dynamic", hide_index=True, column_config={
        "Name": spalte.TextColumn(default="Eigene Last"),
        "Sparte": spalte.SelectboxColumn(options=list(SPARTEN), default="Strom", required=True),
        "kW": spalte.NumberColumn(min_value=0.0, default=1.0, required=True),
        "von": spalte.NumberColumn("von Uhr", min_value=0, max_value=24, step=1, default=0, required=True),
        "bis": spalte.NumberColumn("bis Uhr", min_value=0, max_value=24, step=1, default=24, required=True,
                                   help="Darf über Mitternacht gehen, zum Beispiel 22 bis 6. Gleiche Uhrzeit = ganztags"),
        "Tage": spalte.SelectboxColumn(options=list(LASTTAGE), default="Alle Tage", required=True),
        "ab Monat": spalte.SelectboxColumn(options=MONATSWAHL, default=1, required=True),
        "bis Monat": spalte.SelectboxColumn(options=MONATSWAHL, default=12, required=True),
        "Ferien": spalte.CheckboxColumn("auch in Ferien", default=True),
        "Raumwärme": spalte.NumberColumn("als Raumwärme in %", min_value=0, max_value=100, default=0,
                                         help="Nur Strom: Anteil, der das Gebäude mitheizt")})
    voll = df.dropna(subset=["Sparte", "kW", "von", "bis", "Tage", "ab Monat", "bis Monat"])
    return [dict(sparte=z["Sparte"], leistung=float(z["kW"]), von=int(z["von"]), bis=int(z["bis"]), tage=z["Tage"],
                 monat_von=int(z["ab Monat"]), monat_bis=int(z["bis Monat"]),
                 ferien=bool(z["Ferien"]) if pd.notna(z["Ferien"]) else False,
                 raumwaerme=float(z["Raumwärme"]) if pd.notna(z["Raumwärme"]) else 0.0)
            for z in voll.to_dict("records")]


def _verbraucher(nr):
    g = {}
    with design.karte("eg_verbraucher"):
        st.subheader("Strom, Heizung, Kühlung")
        links, rechts = st.columns(2)
        g["grund"] = _feld(links, "Grundlast in W/m²", nr, "grund", help="Läuft immer: Kühlgeräte, IT, Bereitschaft")
        g["geraete"] = _feld(rechts, "Geräte in W/m²", nr, "geraete",
                             help="Mittlere Leistung bei voller Belegung. Folgt der Anwesenheit, in Wohngebäuden mit "
                                  "Spitzen mittags und abends.")
        g["licht"] = _feld(links, "Beleuchtung in W/m²", nr, "licht")
        g["tageslicht"] = _feld(rechts, "Durch Tageslicht ersetzbar in %", nr, "tageslicht", max_value=100, step=5)
        g["kuehlen"] = st.toggle("Gebäude wird gekühlt", key=design.eingabe(_key(nr, "kuehlen"), False))
        g["soll_kuehl"], g["max_kuehl"] = 26.0, 50
        if g["kuehlen"]:
            links, rechts = st.columns(2)
            g["soll_kuehl"] = _feld(links, "Kühlen ab Raumtemperatur in °C", nr, "soll_kuehl", 26.0, step=0.5,
                                    min_value=16.0, max_value=35.0, help="Gekühlt wird nur während der Nutzung.")
            g["max_kuehl"] = _feld(rechts, "Kühlleistung höchstens in W/m²", nr, "max_kuehl", 50, step=5, min_value=1)
        with st.expander("Heizleistung"):
            links, rechts = st.columns(2)
            g["norm_aussen"] = _feld(links, "Norm-Außentemperatur in °C", nr, "norm_aussen", -12.0, min_value=-30.0,
                                     max_value=10.0, step=1.0)
            g["heizgrenze"] = _feld(rechts, "Heizgrenze in °C", nr, "heizgrenze", 15.0, step=0.5, max_value=30.0,
                                    help="Tagesmittel der Außentemperatur, ab dem die Heizung aus ist")
            g["reserve"] = _feld(links, "Aufheizreserve in %", nr, "reserve", 25, step=5,
                                 help="Aufschlag auf die Heizlast. Er begrenzt die Spitze nach der Absenkung.")
        with st.expander("Schwankungen im Alltag"):
            g["zufall"] = st.toggle("Zufällige Schwankungen", key=design.eingabe(_key(nr, "zufall"), False),
                                    help="Für Geräte und Warmwasser. Je weniger Personen, desto stärker. Der "
                                         "Jahresbedarf bleibt gleich.")
            g["variante"] = _feld(st, "Variante", nr, "variante", nr, min_value=1,
                                  help="Gleiche Nummer = gleiche Schwankungen")
        with st.expander("An bekannten Jahresverbrauch anpassen"):
            st.caption("In kWh je Gebäude, 0 = nicht anpassen. Wärme und Kälte als Nutzenergie, also ohne "
                       "Kesselverluste und nicht als Strom der Kältemaschine.")
            for spalte, sparte, feld in zip(st.columns(3), SPARTEN, ("ziel_waerme", "ziel_kaelte", "ziel_strom")):
                g[feld] = _feld(spalte, sparte, nr, feld, 0, step=500)
    return g


def _eingaben(nr):
    links, mitte, rechts = st.columns(3)
    with links:
        g = _gebaeude(nr)
    with mitte:
        g |= _verhalten(nr, g["typ"])
    with rechts:
        g |= _verbraucher(nr)
    with design.karte("eg_lasten"):
        st.subheader("Eigene Lasten")
        st.caption("Zum Beispiel Serverkühlung, Prozesswärme oder eine Maschine mit festem Zeitplan. Uhrzeiten in "
                   "Ortszeit. Unvollständige Zeilen zählen nicht.")
        g["lasten"] = _eigene_lasten(nr)
    return g


# %% Ergebnis

def _hinweise(g, kennwerte):
    for sparte, faktor in kennwerte["faktoren"].items():
        if not 0.5 <= faktor <= 2:
            st.warning(f"{g['name']}: Für den bekannten Jahresverbrauch wurde {sparte} mit dem Faktor {zahl(faktor)} "
                       "angepasst. So große Abweichungen deuten auf unpassende Eingaben hin, die Spitzenlast ist dann "
                       "nicht belastbar.")
    if kennwerte["zu_kalt"] > 50:
        st.warning(f"{g['name']}: In {kennwerte['zu_kalt']} Nutzungsstunden reicht die Heizleistung nicht. Mehr "
                   "Aufheizreserve oder längeres Vorheizen hilft.")
    if kennwerte["zu_warm"] > 100:
        st.info(f"{g['name']}: In {kennwerte['zu_warm']} Nutzungsstunden ist es über 26,5 °C warm.")


def _uebersicht(ergebnisse):
    zeilen = []
    for g, df, kennwerte in ergebnisse:
        flaeche = g["flaeche"] * g["anzahl"]
        zeilen.append({"Gebäude": g["name"], "Fläche in m²": flaeche,
                       "Raumwärme in kWh/m²": df["Raumwärme"].sum() / flaeche,
                       "Warmwasser in kWh/m²": df["Warmwasser"].sum() / flaeche,
                       "Kälte in kWh/m²": df["Kälte"].sum() / flaeche, "Strom in kWh/m²": df["Strom"].sum() / flaeche,
                       "Höchste Wärmelast in kW": df["Wärme"].max(), "Höchste Kältelast in kW": df["Kälte"].max(),
                       "Höchste Stromlast in kW": df["Strom"].max(),
                       "Heizlast (Auslegung) in kW": kennwerte["heizlast"]})
    with design.karte("eg_uebersicht"):
        st.subheader("Gebäude im Überblick")
        design.tabelle(pd.DataFrame(zeilen), ziffern=3)


def _export(summe, ergebnisse, ortszeit):
    tabelle = pd.DataFrame({"Datum (UTC)": summe.index, "Ortszeit": ortszeit.to_numpy()})
    for sparte, teile in SPARTEN.items():
        for name in [sparte] + teile:
            tabelle[f"{name} in kW"] = summe[name].to_numpy()
    for i, (g, df, _) in enumerate(ergebnisse, start=1):
        for name in SPARTEN:
            if len(ergebnisse) > 1:
                tabelle[f"{i} {g['name']}: {name} in kW"] = df[name].to_numpy()
        tabelle[f"{i} {g['name']}: Raumtemperatur in °C"] = df["Raumtemperatur"].to_numpy()
        tabelle[f"{i} {g['name']}: Anwesenheit in %"] = df["Anwesenheit"].to_numpy()
    return tabelle


def _wochen(weather, kal):
    """Kälteste, mittlere und wärmste volle Kalenderwoche als Auswahl der Stunden"""
    montag = kal["Ortszeit"].dt.normalize() - pd.to_timedelta(kal["Ortszeit"].dt.dayofweek, unit="D")
    gruppe = pd.Series(weather["temperature_2m"].to_numpy()).groupby(montag)
    mittel = gruppe.mean()[gruppe.size() >= 167].sort_values()
    return {name: (montag == mittel.index[i]).to_numpy()
            for name, i in (("Kälteste Woche", 0), ("Mittlere Woche", len(mittel) // 2), ("Wärmste Woche", -1))}


def _ergebnis(ergebnisse, weather, ort):
    spalten = list(SPARTEN) + [teil for teile in SPARTEN.values() for teil in teile]
    summe = sum(df[spalten] for _, df, _ in ergebnisse)
    kal = nutzung.kalender(weather.index)
    st.subheader("Ergebnis" if len(ergebnisse) == 1 else f"Summe aus {len(ergebnisse)} Einträgen")
    aktiv = [s for s in SPARTEN if summe[s].max() > 0]
    if not aktiv:
        st.info("Mit diesen Eingaben entsteht kein Bedarf.")
        return
    for sparte in aktiv:
        menge, spitze = summe[sparte].sum(), summe[sparte].max()
        design.kennzahlen((f"{sparte} im Jahr", menge / 1000, "MWh"), (f"Höchste Last {sparte}", spitze, "kW"),
                          (f"Volllaststunden {sparte}", zahl(menge / spitze, "h", 0), ""))
    for g, _, kennwerte in ergebnisse:
        _hinweise(g, kennwerte)

    farben = {"Wärme": design.WAERME, "Kälte": design.BLAU, "Strom": design.STROM}
    ansichten = {name: lambda wahl=wahl: design.bild_woche(
        summe.loc[wahl, aktiv].set_axis(kal.loc[wahl, "Ortszeit"]), farben)
        for name, wahl in _wochen(weather, kal).items()}
    ansichten["Monate"] = lambda: design.bild_monate(summe[aktiv].groupby(kal["monat"].to_numpy()).sum() / 1000, farben)
    ansichten["Dauerlinie"] = lambda: design.bild_dauerlinie(summe[aktiv], farben)
    design.diagrammkarte(f"Lastgänge in {ort.stadt} {ort.jahr}", ansichten, "eg_auswertung")
    design.lastgaenge([(summe[s], s, "kW", farben[s]) for s in aktiv], key="eg_jahr")
    _uebersicht(ergebnisse)
    common.download("Lastgänge herunterladen", _export(summe, ergebnisse, kal["Ortszeit"]),
                    f"Lastgaenge_Gebaeude_{ort.stadt}_{ort.jahr}.xlsx", key="dl_eg")


def bereich():
    ort = common.ort_oder_hinweis()
    if not st.session_state.get("eg_nummern"):
        _anlegen()
    nummern = st.session_state["eg_nummern"]
    daten = st.session_state.setdefault("eg_daten", {})
    with st.container(horizontal=True, vertical_alignment="center"):
        nr = nummern[0]
        if len(nummern) > 1:
            nr = design.umschalter(st.pills, "Gebäude", nummern, "eg_wahl", label_visibility="collapsed",
                                   format_func=lambda n: st.session_state.get(f"eingabe_eg_{n}_name") or f"Gebäude {n}")
        st.button("Gebäude hinzufügen", icon=":material/add:", on_click=_anlegen)
        if len(nummern) > 1:
            st.button("Dieses Gebäude entfernen", icon=":material/delete:", on_click=_entfernen, args=(nr,))
    daten[nr] = _eingaben(nr)

    weather = common.wetter_laden(ort)
    if weather is None:
        return
    ergebnisse = []
    for n in nummern:
        try:
            ergebnisse.append((daten[n], *berechnen(daten[n], ort, weather)))
        except GebaeudeError as error:
            st.error(f"{daten[n]['name']}: {error}")
            return
    _ergebnis(ergebnisse, weather, ort)
    with st.expander("Grundlagen und Grenzen"):
        st.markdown("""
- **Raumwärme und Kälte:** vereinfachtes Stundenverfahren nach ISO 13790 mit einem Raumknoten für das ganze Gebäude. Kälte ohne Entfeuchtung.
- **Nutzerverhalten:** Die Anwesenheit steuert Geräte, Licht, Lüftung, Warmwasser, Personenwärme und Raumtemperatur gemeinsam.
- **Vorgaben:** gerundete Richtwerte, keine Normwerte. Bekannte Werte immer eintragen.
- **Zeit:** Zeitpläne in deutscher Ortszeit mit Sommerzeit und bundesweiten Feiertagen. Jahresverlauf in UTC, im Excel stehen beide Zeiten.
- **Auflösung:** Stundenmittel. Kurze Spitzen, etwa Anlaufströme oder die 15-Minuten-Leistung für den Netzanschluss, liegen höher.
- **Nicht geeignet** als Nachweis oder Auslegung nach DIN EN 12831 oder VDI 2078.
""")
