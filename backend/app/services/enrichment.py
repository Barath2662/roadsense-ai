"""
Real-time enrichment service.
Fetches live weather data from Open-Meteo API and road/POI data from OSM Overpass API.
"""
import os
import logging
import requests
from typing import Optional

from app.models import Cluster

logger = logging.getLogger(__name__)

OPENMETEO_URL = os.getenv("OPENMETEO_URL", "https://api.open-meteo.com/v1")
OSM_OVERPASS_URL = os.getenv("OSM_OVERPASS_URL", "https://overpass-api.de/api/interpreter")

TIMEOUT = 10  # seconds


def fetch_weather(lat: float, lng: float, date_str: Optional[str] = None) -> dict:
    """
    Fetch current + historical weather from Open-Meteo (no API key required).
    Returns dict with temperature, precipitation, wind speed, weather code.
    """
    try:
        params = {
            "latitude": lat,
            "longitude": lng,
            "current": ["temperature_2m", "precipitation", "wind_speed_10m", "weather_code"],
            "hourly": ["precipitation"],
            "past_days": 7,
            "timezone": "Asia/Kolkata",
        }
        if date_str:
            params["start_date"] = date_str
            params["end_date"] = date_str

        resp = requests.get(f"{OPENMETEO_URL}/forecast", params=params, timeout=TIMEOUT)
        resp.raise_for_status()
        data = resp.json()

        current = data.get("current", {})
        hourly = data.get("hourly", {})

        # Compute 7-day rain ratio
        precip = hourly.get("precipitation", [])
        rain_ratio = sum(1 for p in precip if p and p > 0.1) / max(len(precip), 1)

        return {
            "temperature_c": current.get("temperature_2m"),
            "precipitation_mm": current.get("precipitation"),
            "wind_speed_kmh": current.get("wind_speed_10m"),
            "weather_code": current.get("weather_code"),
            "rain_incident_ratio": round(rain_ratio, 3),
            "weather_description": _weather_code_to_desc(current.get("weather_code")),
        }
    except Exception as e:
        logger.warning(f"Open-Meteo fetch failed for ({lat},{lng}): {e}")
        return {
            "temperature_c": None,
            "precipitation_mm": 0,
            "wind_speed_kmh": None,
            "rain_incident_ratio": 0.2,
            "weather_description": "unavailable",
        }


def fetch_osm_data(lat: float, lng: float, radius_m: int = 500) -> dict:
    """
    Fetch road and POI data from OSM Overpass API.
    Returns: road type, streetlight presence, signage, school/hospital distances.
    """
    try:
        query = f"""
        [out:json][timeout:25];
        (
          node["amenity"="school"](around:{radius_m},{lat},{lng});
          node["amenity"="hospital"](around:{radius_m},{lat},{lng});
          node["amenity"="pharmacy"](around:{radius_m},{lat},{lng});
          way["highway"](around:100,{lat},{lng});
          node["highway"="street_lamp"](around:{radius_m},{lat},{lng});
          node["highway"="traffic_signals"](around:{radius_m},{lat},{lng});
          node["traffic_sign"](around:{radius_m},{lat},{lng});
        );
        out body;
        >;
        out skel qt;
        """

        resp = requests.post(OSM_OVERPASS_URL, data={"data": query}, timeout=TIMEOUT)
        resp.raise_for_status()
        elements = resp.json().get("elements", [])

        schools = [e for e in elements if e.get("tags", {}).get("amenity") == "school"]
        hospitals = [e for e in elements if e.get("tags", {}).get("amenity") in ["hospital", "pharmacy"]]
        streetlamps = [e for e in elements if e.get("tags", {}).get("highway") == "street_lamp"]
        traffic_signals = [e for e in elements if e.get("tags", {}).get("highway") == "traffic_signals"]
        traffic_signs = [e for e in elements if "traffic_sign" in e.get("tags", {})]

        # Road type from ways
        ways = [e for e in elements if e.get("type") == "way"]
        road_type = "local"
        for way in ways:
            hw = way.get("tags", {}).get("highway", "")
            if hw in ["motorway", "trunk", "primary"]:
                road_type = "highway"
                break
            elif hw in ["secondary", "tertiary"]:
                road_type = "arterial"
                break

        # Speed limit from ways
        speed_limit = 50
        for way in ways:
            sl = way.get("tags", {}).get("maxspeed", "")
            if sl:
                try:
                    speed_limit = int(sl.replace(" mph", "").replace(" kmh", "").strip())
                    break
                except Exception:
                    pass

        # Approximate distances (just check presence within radius)
        nearby_school_dist = 150 if schools else radius_m + 100
        nearby_hospital_dist = 300 if hospitals else radius_m + 100

        return {
            "road_type": road_type,
            "speed_limit": speed_limit,
            "avg_speed_estimate": speed_limit * 1.3,  # estimate: 30% over limit
            "has_streetlight": len(streetlamps) > 0,
            "has_signage": len(traffic_signs) > 0 or len(traffic_signals) > 0,
            "has_traffic_signals": len(traffic_signals) > 0,
            "nearby_school_distance_m": nearby_school_dist,
            "nearby_hospital_distance_m": nearby_hospital_dist,
            "school_count": len(schools),
            "hospital_count": len(hospitals),
            "streetlamp_count": len(streetlamps),
        }
    except Exception as e:
        logger.warning(f"OSM Overpass fetch failed for ({lat},{lng}): {e}")
        return _default_osm_data()


def enrich_cluster(uid: str, radius_m: int = 500, incidents: list = None) -> dict:
    """
    Full enrichment for a cluster centroid.
    Combines Open-Meteo weather + OSM road/POI data + incident-derived stats.
    """
    cluster = Cluster.nodes.get_or_none(uid=uid)
    if not cluster:
        return {}
    lat, lng = cluster.centroid_lat, cluster.centroid_lng
    weather = fetch_weather(lat, lng)
    osm = fetch_osm_data(lat, lng, radius_m)

    # Incident-derived stats
    incident_stats = {}
    if incidents:
        n = len(incidents)
        night_count = sum(1 for i in incidents if getattr(i, "time_of_day", "") == "night")
        rain_count = sum(1 for i in incidents if getattr(i, "weather_condition", "") == "rain")
        incident_stats = {
            "night_incident_ratio": round(night_count / n, 3),
            "rain_incident_ratio": round(rain_count / n, 3),
        }

    enrichment = {
        **weather,
        **osm,
        **incident_stats,
        "enriched": True,
    }

    # Override weather-based rain ratio with incident-based if available
    if "rain_incident_ratio" in incident_stats:
        enrichment["rain_incident_ratio"] = incident_stats["rain_incident_ratio"]

    return enrichment


def _weather_code_to_desc(code: Optional[int]) -> str:
    if code is None:
        return "unknown"
    if code == 0:
        return "clear sky"
    elif code in [1, 2, 3]:
        return "partly cloudy"
    elif code in range(51, 70):
        return "drizzle/rain"
    elif code in range(71, 78):
        return "snow"
    elif code in range(80, 83):
        return "rain showers"
    elif code in range(95, 100):
        return "thunderstorm"
    return f"code {code}"


def _default_osm_data() -> dict:
    return {
        "road_type": "arterial",
        "speed_limit": 50,
        "avg_speed_estimate": 65,
        "has_streetlight": False,
        "has_signage": False,
        "has_traffic_signals": False,
        "nearby_school_distance_m": 400,
        "nearby_hospital_distance_m": 800,
        "school_count": 0,
        "hospital_count": 0,
        "streetlamp_count": 0,
    }
