# Aufgabe: Seite „Stoffdaten“ mit CoolProp

## Ziel
Neuer Menüpunkt „Stoffdaten“: Stoff wählen, Zustand eingeben, Stoffwerte sofort sehen, dazu ein Diagramm mit dem Zustandspunkt. Ersetzt das Nachschlagen in Dampftafel und h-x-Diagramm.

## Umfang in Stufen
Nach jeder Stufe kurz zeigen, dann weiter.

1. **Wasser und Dampf, weitere Reinstoffe**
   - Zustand aus zwei Größen: p/T, p/x, T/x, p/h, p/s
   - Ausgabe: T, p, Dichte, spezifisches Volumen, h, s, u, cp, Dampfgehalt, Phase, Viskosität, Wärmeleitfähigkeit
   - Sättigungstabelle über Druck oder Temperatur mit Excel-Download
   - Diagramme: T-s, h-s, log p-h mit Sättigungslinie und Zustandspunkt
2. **Kältemittel, feuchte Luft, Wasser-Glykol**
   - Feuchte Luft (`HAPropsSI`): Taupunkt, Feuchtkugeltemperatur, absolute Feuchte, Enthalpie, h-x-Diagramm
3. **Gasgemische aus geprüfter Auswahl**
   - Erdgas mit Wasserstoff, Biogas; Zusammensetzung in Mol-%, Summe muss 100 ergeben
4. **Einfache Prozesse** (später): Drossel, Verdichter, Turbine, Wärmepumpenkreis

## Technik
- Rechnung in `core/stoffdaten.py`, Seite in `views/stoffdaten.py`, Eintrag in `main.py`
- `CoolProp==8.2.0` in `requirements.txt`; läuft mit Python 3.13
- Kein Ort nötig, die Seite muss ohne Stadt funktionieren
- Einheiten in der Oberfläche: °C, bar (absolut), kJ/kg, kJ/(kg·K), kg/m³. CoolProp rechnet in K, Pa, J.
- Diagrammlinien zwischenspeichern (`st.cache_data`), da viele Einzelwerte berechnet werden
- Fehler von CoolProp als verständlichen deutschen Hinweis zeigen, mit gültigem Bereich des Stoffs

## Bereits getestet (CoolProp 8.2.0, Linux, 28.12.2026)
- Rechnen: Wasser, R290, R600a, R717, R744, R32, R134a, R1234yf, R1234ze(E), R404A, R407C, R410A, R507A sowie `R454B.mix`, `R454C.mix`, `R513A.mix`, `R452B.mix`, `R448A.mix`
- Rechnen: Methan/Wasserstoff, Methan/CO2, Methan/Ethan/Stickstoff, Methan/CO2/Wasser, Ethanol/Wasser, Wasser-Glykol (`INCOMP::MEG`), feuchte Luft
- **Rechnet nicht:** Ammoniak/Wasser (Stoffpaardaten fehlen)

## Grenzen, auf der Seite nennen
- Gemische: laut Dokumentation nur p/T, p/x und T/x als Eingabe
- Für fehlende Stoffpaare keine Näherung (`linear`, `Lorentz-Berthelot`) verwenden, die Werte können völlig falsch sein
- Enthalpie und Entropie hängen vom gewählten Nullpunkt ab. Zwischen verschiedenen Quellen nur Differenzen vergleichen.
- Kältemittelgemische mit Temperaturgleit haben bei gleichem Druck verschiedene Siede- und Taupunkte

## Kontrollwerte
| Zustand | Wert |
|---|---|
| Wasser, 10 bar, Siedetemperatur | 179,88 °C |
| Dampf, 10 bar, 250 °C, Enthalpie | 2943,1 kJ/kg |
| Luft, 20 °C, 50 %, 1,01325 bar, absolute Feuchte | 7,29 g/kg |
| Luft, 20 °C, 50 %, 1,01325 bar, Feuchtkugeltemperatur | 13,78 °C |

## Vor dem Start mit mir klären
1. Welche Stoffe sollen in der Auswahl stehen?
2. Welche Stufen zuerst?
3. Druck nur absolut oder auch als Überdruck?
