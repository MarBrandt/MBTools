"""Abruf stündlicher Wetterdaten von der Open-Meteo Historical Weather API (siehe SPEC.md)."""
import pandas as pd
import requests

URL = "https://archive-api.open-meteo.com/v1/archive"

# Diese Werte gehen in Berechnungen ein: hier sind keine Lücken erlaubt
REQUIRED = ["temperature_2m", "global_tilted_irradiance",
            "wind_speed_10m", "wind_speed_100m"]

# Nur für den Export
EXTRA = [
    "relative_humidity_2m", "dew_point_2m", "surface_pressure", "pressure_msl",
    "shortwave_radiation", "diffuse_radiation", "direct_radiation",
    "direct_normal_irradiance",
    "wind_direction_10m", "wind_direction_100m", "wind_gusts_10m",
    "precipitation", "rain", "snowfall", "snow_depth",
    "cloud_cover", "cloud_cover_low", "cloud_cover_mid", "cloud_cover_high",
]
for layer in ["0_to_7cm", "7_to_28cm", "28_to_100cm", "100_to_255cm"]:
    EXTRA += [f"soil_temperature_{layer}", f"soil_moisture_{layer}"]


class WeatherError(Exception):
    """Verständliche Fehlermeldung für die Oberfläche."""


def fetch_weather(lat, lon, year, tilt=0, azimuth=180):
    """Stundenwerte für ein Kalenderjahr, Zeitindex in UTC.

    azimuth in der Zählweise der App: 0° Nord, 90° Ost, 180° Süd, 270° West.
    """
    params = {
        "latitude": lat,
        "longitude": lon,
        "start_date": f"{year}-01-01",
        "end_date": f"{year}-12-31",
        "hourly": ",".join(REQUIRED + EXTRA),
        "tilt": tilt,
        "azimuth": azimuth - 180,  # Open-Meteo: 0° = Süd
        "wind_speed_unit": "ms",
        "timezone": "UTC",
    }
    try:
        response = requests.get(URL, params=params, timeout=60)
        data = response.json()
    except (requests.RequestException, ValueError) as error:
        raise WeatherError(f"Open-Meteo ist nicht erreichbar: {error}") from error
    if response.status_code != 200 or "hourly" not in data:
        raise WeatherError(f"Open-Meteo meldet: {data.get('reason', response.status_code)}")

    df = pd.DataFrame(data["hourly"])
    df.index = pd.to_datetime(df.pop("time"))
    df = df.apply(pd.to_numeric, errors="coerce")

    expected = len(pd.date_range(f"{year}-01-01", f"{year}-12-31 23:00", freq="h"))
    if len(df) != expected:
        raise WeatherError(f"{len(df)} statt {expected} Stunden erhalten")
    gaps = [name for name in REQUIRED if df[name].isna().any()]
    if gaps:
        raise WeatherError(f"Fehlende Werte bei: {', '.join(gaps)}")
    return df
