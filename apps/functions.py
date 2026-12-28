# -*- coding: utf-8 -*-
"""
Created on Wed Feb 16 15:29:36 2022

@author: Markus Brandt
"""

from io import BytesIO
import pandas as pd
import numpy as np

import datetime

import demandlib.bdew as bdew
import demandlib.particular_profiles as profiles


import streamlit as st

from geopy.geocoders import Nominatim, OpenCage

import folium
from folium.features import LatLngPopup



# %% Funktionen

@st.cache_data
def convert_df(df):
    return df.to_csv().encode('utf-8')


def wind_power(weather, hub_height, power_curve, speed_steps, nominal_power):
    '''
    weather: DataFrame mit wind_speed_10m und wind_speed_100m in m/s
    power_curve: relative Leistung (0..1) zu den Windgeschwindigkeiten speed_steps
    Rückgabe: (Leistung in kW, Windgeschwindigkeit auf Nabenhöhe in m/s)
    '''
    v10 = weather["wind_speed_10m"].to_numpy(dtype=float)
    v100 = weather["wind_speed_100m"].to_numpy(dtype=float)
    valid = (v10 > 0) & (v100 > 0)
    # Exponent des Potenzgesetzes je Stunde, auf 0..0,6 begrenzt (Ausreißer bei Schwachwind)
    alpha = np.zeros(len(v10))
    alpha[valid] = np.clip(np.log(v100[valid] / v10[valid]) / np.log(10), 0, 0.6)
    v_hub = v100 * (hub_height / 100) ** alpha
    power = np.interp(v_hub, speed_steps, power_curve, right=0) * nominal_power
    return (pd.Series(power, index=weather.index),
            pd.Series(v_hub, index=weather.index))


@st.cache_data
def pv_power(irradiance, eta_pv=0.17, eta_wr=0.98, system_loss=0.17):
    '''
    irradiance: Gesamtstrahlung auf der Modulebene in kW/m²
    Rückgabe: PV-Leistung in kW je m² Modulfläche
    '''
    return irradiance * (1-system_loss) * eta_pv * eta_wr


@st.cache_data
def vorlauftemperatur(x,y,umgebungstemperatur):
    '''
    paramter
    --------
    x : list
        x values to calculate a polyfit of feed flow temperature (Kennlinie Umgebungstemperatur)
    y : list
        y values to calculate polyfit (Kennlinie Vorlauftemperatur)
    umgebungstemperatur : numeric
        ambient temperature
        
    returns
    -------
    feed flow temperature : numeric
        feed flow temperature in dependet on ambient temperature
    '''
    x, y = x, y
    fit = np.polyfit(x,y,3)
    t_u = []
    for t in umgebungstemperatur:
        if t > x[len(x)-1]:
            t_u.append(x[len(x)-1])
        elif t < x[0]:
            t_u.append(x[0])
        else:
            t_u.append(t)
    return np.polyval(fit,t_u)

@st.cache_data
def st_power(umgebungstemperatur, vorlauftemperatur, ruecklauftemperatur,
             irradiance, eta_k0=0.73, a1=1.7, a2=0.016):
    '''
    irradiance: Gesamtstrahlung auf der Kollektorebene in kW/m²
    Rückgabe: thermische Leistung in kW je m² Kollektorfläche
    '''
    irradiance = np.asarray(irradiance, dtype=float)
    delta_t = (np.asarray(vorlauftemperatur) + np.asarray(ruecklauftemperatur)) / 2 - np.asarray(umgebungstemperatur)
    with np.errstate(divide='ignore', invalid='ignore'):
        eta_k = eta_k0 - (a1 * delta_t + a2 * delta_t**2) / (irradiance * 1000)
    # ohne Strahlung oder bei negativem Wirkungsgrad kein Ertrag
    eta_k = np.where((irradiance > 0) & (eta_k > 0), eta_k, 0)
    return irradiance * eta_k


@st.cache_data
def location_coordinates(city, country):
    geolocator = OpenCage(api_key="2c498a4de17a4cdb885695272a1dc15f")
    coordinates = geolocator.geocode(city+','+ country, timeout=10)
    return coordinates

# @st.cache
def create_map(city, longitude, latitude, zoom_start=10):
    m=folium.Map([latitude, longitude], zoom_start=zoom_start)
    m.add_child(LatLngPopup())
    
    folium.Marker(
    location=[latitude, longitude],
    popup=city,
    ).add_to(m)
    return m

def to_excel(df):
    output = BytesIO()
    writer = pd.ExcelWriter(output, engine='xlsxwriter')
    df.to_excel(writer, index=False, sheet_name='Sheet1')
    workbook = writer.book
    worksheet = writer.sheets['Sheet1']
    format1 = workbook.add_format({'num_format': '#,##0.00'}) 
    worksheet.set_column('A:A', None, format1)  
    writer.close()
    processed_data = output.getvalue()
    return processed_data

def bdew_heat_demand(year, building_class, ann_demands_per_type, holidays, temperature):
    demand = pd.DataFrame(
        index=pd.date_range(
            datetime.datetime(year, 1, 1, 0), periods=len(temperature), freq="h"
        )
    )
    
    for entry in ann_demands_per_type:
        if entry == "efh" or entry == "mfh":
            demand[entry.upper()] = bdew.HeatBuilding(
                demand.index,
                holidays=holidays,
                temperature=temperature,
                shlp_type=entry,
                building_class=building_class,
                wind_class=1,
                annual_heat_demand=ann_demands_per_type[entry],
               name=entry,
            ).get_bdew_profile()
        else:
            demand[entry.upper()] = bdew.HeatBuilding(
                demand.index,
                holidays=holidays,
                temperature=temperature,
                shlp_type=entry,
                wind_class=1,
                annual_heat_demand=ann_demands_per_type[entry],
                name=entry,
            ).get_bdew_profile()
    return demand


def bdew_electricity_demand(year, ann_el_demand_per_sector, holidays):
    e_slp = bdew.ElecSlp(year, holidays=holidays)
    demand = e_slp.get_scaled_power_profiles(ann_el_demand_per_sector).resample("h").mean()
    return demand


def find_location(city, country):                                               # same function as location_coordinates but without streamlit cache -> to hide operation in app
    geolocator = OpenCage(api_key="2c498a4de17a4cdb885695272a1dc15f")
    coordinates = geolocator.geocode(city+','+ country, timeout=10)
    return coordinates
