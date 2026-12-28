"""Schnelltest: python -m tests.test_open_meteo"""
from core.open_meteo import fetch_weather

LAT, LON = 53.55, 10.0  # Hamburg

for year in (2019, 2004):
    south = fetch_weather(LAT, LON, year, tilt=35, azimuth=180)
    empty = [c for c in south.columns if south[c].isna().all()]
    print(f"\n{year}: {len(south)} Stunden, {len(south.columns)} Parameter")
    print("Leere Spalten:", empty or "keine")
    print(f"Mittlere Temperatur: {south['temperature_2m'].mean():.1f} °C")
    print(f"Mittlerer Wind 100 m: {south['wind_speed_100m'].mean():.1f} m/s")
    print(f"Strahlung Süd 35°: {south['global_tilted_irradiance'].sum() / 1000:.0f} kWh/m²")

north = fetch_weather(LAT, LON, 2004, tilt=35, azimuth=0)
print(f"Strahlung Nord 35°: {north['global_tilted_irradiance'].sum() / 1000:.0f} kWh/m²")
