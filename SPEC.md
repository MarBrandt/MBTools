# SPEC: Wetterdaten von renewables.ninja auf Open-Meteo umstellen

Status: Entwurf, offene Punkte unten

## Ziel
Alle Wetterdaten kommen aus der Open-Meteo Historical Weather API (privates, nicht kommerzielles Projekt).
PV- und Windleistung, bisher von renewables.ninja geliefert, werden selbst berechnet.

## Nicht Teil dieser Änderung
- OpenCage (Koordinatensuche) bleibt
- Neue Oberfläche, BDEW-Feiertage, sonstige Umbauten

## Eingaben an die Schnittstelle
- latitude, longitude, start_date, end_date (ein Kalenderjahr), Zeitzone UTC
- Stündlich: die Parameter aus dem Abschnitt „Wetterparameter“
- tilt: wie in der App
- azimuth: **Open-Meteo zählt 0° = Süd, die App 180° = Süd.** azimuth = App-Wert − 180
- wind_speed_unit=ms (Standard wäre km/h)

## Wetterparameter

| Gruppe | Open-Meteo-Name | Einheit | Verwendung |
|---|---|---|---|
| Luft | temperature_2m | °C | Berechnung |
| Luft | relative_humidity_2m | % | nur Export |
| Luft | dew_point_2m | °C | nur Export |
| Luft | surface_pressure, pressure_msl | hPa | nur Export |
| Strahlung | global_tilted_irradiance | W/m² | Berechnung |
| Strahlung | shortwave_radiation, diffuse_radiation, direct_radiation, direct_normal_irradiance | W/m² | nur Export |
| Wind | wind_speed_10m, wind_speed_100m | m/s | Berechnung |
| Wind | wind_direction_10m, wind_direction_100m | ° | nur Export |
| Wind | wind_gusts_10m | m/s | nur Export |
| Niederschlag | precipitation, rain | mm | nur Export |
| Niederschlag | snowfall | cm | nur Export |
| Niederschlag | snow_depth | m | nur Export |
| Bewölkung | cloud_cover, cloud_cover_low, cloud_cover_mid, cloud_cover_high | % | nur Export |
| Boden | soil_temperature_0_to_7cm, _7_to_28cm, _28_to_100cm, _100_to_255cm | °C | nur Export |
| Boden | soil_moisture_0_to_7cm, _7_to_28cm, _28_to_100cm, _100_to_255cm | m³/m³ | nur Export |

„Nur Export“ heißt: Die Werte stehen im Excel-Download der Wetterdaten, gehen aber in keine Berechnung ein.
Die Parameternamen stehen an einer zentralen Stelle im Code, damit sich die Liste leicht erweitern lässt.

## Berechnungen
- **Zeitbezug:** Strahlung ist der Mittelwert der vorangegangenen Stunde, Wind und Temperatur sind Momentanwerte
- **Solarthermie:** nutzt global_tilted_irradiance (W/m²). Die eigene Reflexionsformel mit dem Winkelfehler entfällt
- **PV nach Peakleistung:** P [kW] = kWp × GTI / 1000 × (1 − 0,16)
  (vereinfacht, ohne Temperatureinfluss der Module)
- **PV nach Fläche:** P [kW] = GTI / 1000 × Fläche × Nutzungsgrad × Modulwirkungsgrad × Gesamtverluste wie bisher
- **Wind:** Geschwindigkeit auf Nabenhöhe mit Potenzgesetz, Exponent je Stunde aus 10 m und 100 m
  (Windstille abfangen). Danach Leistung aus wind_power_curves.csv (relative Leistung) × Nennleistung

## Ausgaben
Diagramme wie bisher, eine Zeile je Stunde. Der Wetterdaten-Download behält die bisherigen Spalten
und erhält die zusätzlichen Parameter als weitere Spalten mit deutschem Namen und Einheit.

## Verhalten bei Fehlern
Ist die Schnittstelle nicht erreichbar oder fehlen Werte, zeigt die App eine verständliche Meldung.
Fehlende Werte werden nie stillschweigend durch 0 ersetzt.

## Abnahme
1. Zeilenzahl: 8760 (2019), 8784 (2004, Schaltjahr)
2. Handrechnung: PV und Wind für drei einzelne Stunden stimmen mit der App überein
3. Plausibilität: keine negativen Leistungen, nachts PV = 0, Leistung nie über Nennleistung
4. Ausrichtung: Süd liefert im Jahr mehr als Nord; Ost hat die Spitze vor West
5. Vergleich mit dem alten Stand (gleicher Ort, Jahr 2019). Vorgeschlagene Grenzen, ab denen wir nachforschen:
   - Jahresmitteltemperatur: mehr als 1 K
   - PV-Jahresertrag: mehr als 10 %
   - Windertrag: mehr als 20 %

6. Jeder Parameter der Liste erscheint als Spalte und ist nicht durchgehend leer

## Offene Punkte
- [ ] Referenzdateien von 2019 vorhanden, mit notierten Eingaben (Ort, Neigung, Azimut, Turbine, Nabenhöhe, Leistung)?
- [ ] Passen die Abnahmegrenzen?
- [ ] Haben alle Turbinen der Auswahlliste eine Kurve in der CSV? (bei Umsetzung prüfen)
