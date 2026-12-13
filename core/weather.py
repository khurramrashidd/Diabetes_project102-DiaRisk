"""Weather and geocoding (Open-Meteo, no API key). No Streamlit imports."""
from __future__ import annotations

from typing import Optional

import requests

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
REVERSE_URL = "https://api.bigdatacloud.net/data/reverse-geocode-client"
TIMEOUT = 8
HEADERS = {"User-Agent": "DiaRisk/2.0 (Ibtidaa Tech; ibtidaatech@gmail.com)"}

DEFAULT_PLACE = {"name": "Mumbai, Maharashtra, India", "lat": 19.0760, "lon": 72.8777}

# WMO weather interpretation codes -> (i18n key, emoji)
_WMO = {
    0: ("wx_clear", "☀️"), 1: ("wx_partly", "🌤️"), 2: ("wx_partly", "⛅"), 3: ("wx_cloudy", "☁️"),
    45: ("wx_fog", "🌫️"), 48: ("wx_fog", "🌫️"),
    51: ("wx_drizzle", "🌦️"), 53: ("wx_drizzle", "🌦️"), 55: ("wx_drizzle", "🌦️"),
    56: ("wx_drizzle", "🌧️"), 57: ("wx_drizzle", "🌧️"),
    61: ("wx_rain", "🌧️"), 63: ("wx_rain", "🌧️"), 65: ("wx_rain", "🌧️"),
    66: ("wx_rain", "🌧️"), 67: ("wx_rain", "🌧️"),
    71: ("wx_snow", "🌨️"), 73: ("wx_snow", "🌨️"), 75: ("wx_snow", "❄️"), 77: ("wx_snow", "🌨️"),
    80: ("wx_showers", "🌦️"), 81: ("wx_showers", "🌧️"), 82: ("wx_showers", "⛈️"),
    85: ("wx_snow", "🌨️"), 86: ("wx_snow", "❄️"),
    95: ("wx_thunder", "⛈️"), 96: ("wx_thunder", "⛈️"), 99: ("wx_thunder", "⛈️"),
}


def describe_code(code) -> tuple[str, str]:
    try:
        return _WMO.get(int(code), ("wx_cloudy", "🌡️"))
    except (TypeError, ValueError):
        return ("wx_cloudy", "🌡️")


def fetch_forecast(lat: float, lon: float) -> Optional[dict]:
    """Current conditions + 3-day daily forecast, in the location's own time zone."""
    params = {
        "latitude": round(float(lat), 4),
        "longitude": round(float(lon), 4),
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,precipitation,"
                   "weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                 "precipitation_probability_max",
        "timezone": "auto",
        "forecast_days": 3,
    }
    try:
        r = requests.get(FORECAST_URL, params=params, timeout=TIMEOUT, headers=HEADERS)
        r.raise_for_status()
        data = r.json()
        if "current" not in data or "daily" not in data:
            return None
        return data
    except (requests.RequestException, ValueError):
        return None


def geocode(query: str, lang: str = "en", count: int = 6) -> list[dict]:
    query = (query or "").strip()
    if len(query) < 2:
        return []
    try:
        r = requests.get(GEOCODE_URL, params={"name": query, "count": count, "language": lang,
                                              "format": "json"},
                         timeout=TIMEOUT, headers=HEADERS)
        r.raise_for_status()
        results = r.json().get("results") or []
    except (requests.RequestException, ValueError):
        return []
    out = []
    for g in results:
        parts = [g.get("name"), g.get("admin1"), g.get("country")]
        label = ", ".join(p for p in parts if p)
        if "latitude" in g and "longitude" in g:
            out.append({"name": label, "lat": float(g["latitude"]), "lon": float(g["longitude"])})
    return out


def reverse_geocode(lat: float, lon: float, lang: str = "en") -> Optional[str]:
    try:
        r = requests.get(REVERSE_URL, params={"latitude": lat, "longitude": lon,
                                              "localityLanguage": lang},
                         timeout=TIMEOUT, headers=HEADERS)
        r.raise_for_status()
        d = r.json()
    except (requests.RequestException, ValueError):
        return None
    parts = [d.get("city") or d.get("locality"), d.get("principalSubdivision"), d.get("countryName")]
    label = ", ".join(p for p in parts if p)
    return label or None


def parse_geolocation(value) -> tuple[Optional[tuple[float, float]], Optional[str]]:
    """Normalise the browser geolocation result -> ((lat, lon), None) or (None, error)."""
    if not value:
        return None, None
    if isinstance(value, dict):
        if "error" in value:
            err = value.get("error") or {}
            msg = err.get("message") if isinstance(err, dict) else str(err)
            return None, msg or "permission denied"
        coords = value.get("coords") or {}
        lat, lon = coords.get("latitude"), coords.get("longitude")
        if lat is not None and lon is not None:
            try:
                return (float(lat), float(lon)), None
            except (TypeError, ValueError):
                return None, "invalid coordinates"
    return None, "unexpected response"
