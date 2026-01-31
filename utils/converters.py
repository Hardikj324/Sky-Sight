import requests
import json

def city_to_coordinates(city:str):
    
    geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={city}&count=1"
    geo_response = requests.get(geo_url)
    geo_data = geo_response.json()

    lat = geo_data["results"][0]["latitude"]
    lon = geo_data["results"][0]["longitude"]

    return lat,lon

def calculate_aqi_pm25(concentration):
    breakpoints = [
        (0, 30, 0, 50),
        (31, 60, 51, 100),
        (61, 90, 101, 200),
        (91, 120, 201, 300),
        (121, 250, 301, 400),
        (251, 500, 401, 500)
    ]
    for BP_LO, BP_HI, I_LO, I_HI in breakpoints:
        if BP_LO <= concentration <= BP_HI:
            return round(((I_HI - I_LO) / (BP_HI - BP_LO)) * (concentration - BP_LO) + I_LO)
    if concentration > 500:  # extrapolate beyond Severe
        BP_LO, BP_HI, I_LO, I_HI = breakpoints[-1]
        return round(((I_HI - I_LO) / (BP_HI - BP_LO)) * (concentration - BP_LO) + I_LO)
    return None