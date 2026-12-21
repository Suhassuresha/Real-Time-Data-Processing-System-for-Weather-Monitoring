import logging
import os
import threading
import time
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import requests
from flask import current_app

from .models import Alert, AlertThreshold, WeatherObservation, db

log = logging.getLogger(__name__)
WEATHER_URL = "https://api.openweathermap.org/data/2.5/weather"
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
DEFAULT_CITIES = ["Delhi", "Mumbai", "Chennai", "Bengaluru", "Kolkata", "Hyderabad"]
_scheduler_lock = threading.Lock()
_scheduler_started = False


def configured_cities():
    values = current_app.config.get("CITIES", DEFAULT_CITIES)
    return [city.strip() for city in values if city.strip()]


def _alert_for(city, reading):
    threshold = AlertThreshold.query.filter_by(city=city).first()
    if not threshold:
        return
    messages = []
    if reading["temperature"] > threshold.max_temp:
        messages.append(f"Temperature is {reading['temperature']:.1f}°C, above your {threshold.max_temp:.1f}°C limit.")
    if threshold.min_temp is not None and reading["temperature"] < threshold.min_temp:
        messages.append(f"Temperature is {reading['temperature']:.1f}°C, below your {threshold.min_temp:.1f}°C limit.")
    if threshold.condition and threshold.condition.casefold() in reading["condition"].casefold():
        messages.append(f"Weather condition matched: {reading['condition']}.")
    for message in messages:
        recent = Alert.query.filter_by(city=city, message=message).order_by(Alert.timestamp.desc()).first()
        if not recent or recent.timestamp < datetime.utcnow() - timedelta(hours=6):
            db.session.add(Alert(city=city, message=message))


def fetch_and_store_weather():
    """Fetch current conditions once per configured city and append successful observations."""
    cities, errors = [], []
    for city in configured_cities():
        try:
            reading = _open_meteo_city(city, country_code="IN")
            db.session.add(WeatherObservation(**reading))
            _alert_for(city, reading)
            cities.append({**reading, "observed_at": reading["observed_at"].isoformat()})
        except requests.Timeout:
            errors.append(f"Weather request timed out for {city}.")
        except LookupError as exc:
            errors.append(str(exc))
        except requests.RequestException as exc:
            code = getattr(getattr(exc, "response", None), "status_code", None)
            errors.append(f"Weather provider request failed for {city}" + (f" (HTTP {code})." if code else "."))
        except (KeyError, TypeError, ValueError):
            errors.append(f"Weather provider returned incomplete data for {city}.")

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        log.exception("Could not save weather observations")
        return {"cities": [], "errors": ["Weather data could not be saved to the database."]}
    return {"cities": cities, "errors": errors}


def search_city_weather(city):
    """Return live weather for one ad-hoc city without storing it as a monitored city."""
    query = str(city or "").strip()
    if not query or len(query) > 120:
        raise ValueError("Enter a city name, optionally followed by its country code.")
    result = requests.get(GEOCODING_URL, params={"name": query, "count": 1, "language": "en", "format": "json"}, timeout=12)
    result.raise_for_status()
    places = result.json().get("results") or []
    if not places:
        raise LookupError(f"Could not find ‘{query}’. Try adding a country name, such as ‘Paris, France’.")
    place = places[0]
    response = requests.get(FORECAST_URL, params={
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,weather_code",
        "timezone": "auto",
    }, timeout=12)
    response.raise_for_status()
    current = response.json()["current"]
    observed = datetime.fromisoformat(current["time"])
    offset = int(response.json().get("utc_offset_seconds", 0))
    observed_utc = (observed - timedelta(seconds=offset)).replace(tzinfo=timezone.utc)
    return {
        "city": place.get("name", query), "country": place.get("country_code", ""),
        "temperature": float(current["temperature_2m"]),
        "feels_like": float(current["apparent_temperature"]),
        "humidity": int(current["relative_humidity_2m"]),
        "wind_speed": float(current["wind_speed_10m"]) / 3.6,
        "condition": _weather_description(current["weather_code"]),
        "icon": None, "observed_at": observed_utc.isoformat(), "timezone_offset": offset,
    }


def _open_meteo_city(city, country_code=None):
    place = {"name": city}
    if country_code:
        response = requests.get(GEOCODING_URL, params={"name": city, "count": 5, "language": "en", "format": "json"}, timeout=12)
        response.raise_for_status()
        matches = response.json().get("results") or []
        place = next((item for item in matches if item.get("country_code") == country_code), None)
        if place is None:
            raise LookupError(f"Could not locate {city} in {country_code}.")
    else:
        response = requests.get(GEOCODING_URL, params={"name": city, "count": 1, "language": "en", "format": "json"}, timeout=12)
        response.raise_for_status()
        place = next(iter(response.json().get("results") or []), None)
        if place is None:
            raise LookupError(f"Could not find {city}.")
    result = requests.get(FORECAST_URL, params={
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,wind_speed_10m,weather_code",
        "timezone": "auto",
    }, timeout=12)
    result.raise_for_status()
    payload = result.json()
    current = payload["current"]
    observed = datetime.fromisoformat(current["time"])
    offset = int(payload.get("utc_offset_seconds", 0))
    return {
        "city": city, "observed_at": (observed - timedelta(seconds=offset)).replace(tzinfo=timezone.utc),
        "temperature": float(current["temperature_2m"]), "feels_like": float(current["apparent_temperature"]),
        "humidity": int(current["relative_humidity_2m"]), "wind_speed": float(current["wind_speed_10m"]) / 3.6,
        "condition": _weather_description(current["weather_code"]), "icon": None,
    }


def _weather_description(code):
    if code == 0:
        return "Clear sky"
    if code in (1, 2, 3):
        return "Mainly clear" if code == 1 else "Partly cloudy" if code == 2 else "Overcast"
    if code in (45, 48):
        return "Fog"
    if code in (51, 53, 55, 56, 57):
        return "Drizzle"
    if code in (61, 63, 65, 66, 67, 80, 81, 82):
        return "Rain"
    if code in (71, 73, 75, 77, 85, 86):
        return "Snow"
    if code in (95, 96, 99):
        return "Thunderstorm"
    return "Unknown"


def latest_weather():
    readings = {}
    for city in configured_cities():
        row = (WeatherObservation.query.filter_by(city=city)
               .order_by(WeatherObservation.observed_at.desc()).first())
        if row is not None:
            readings[city] = row.serialize()
    return [readings[city] for city in configured_cities() if city in readings]


def weather_history(city=None, days=7):
    start = datetime.utcnow() - timedelta(days=days)
    query = WeatherObservation.query.filter(WeatherObservation.observed_at >= start)
    if city:
        query = query.filter(db.func.lower(WeatherObservation.city) == city.casefold())
    return [row.serialize() for row in query.order_by(WeatherObservation.observed_at.asc()).all()]


def daily_summary(days=1):
    local_zone = ZoneInfo("Asia/Kolkata")
    first_day = datetime.now(local_zone).date() - timedelta(days=days - 1)
    start = datetime.combine(first_day, datetime.min.time(), tzinfo=local_zone).astimezone(timezone.utc).replace(tzinfo=None)
    observations = WeatherObservation.query.filter(WeatherObservation.observed_at >= start).order_by(WeatherObservation.observed_at.asc()).all()
    groups = defaultdict(list)
    for row in observations:
        observed_at = row.observed_at
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=timezone.utc)
        groups[(row.city, observed_at.astimezone(local_zone).date())].append(row)
    result = []
    for (city, day), rows in sorted(groups.items(), key=lambda item: (item[0][1], item[0][0])):
        result.append({"city": city, "date": day.isoformat(),
                       "average_temperature": round(sum(r.temperature for r in rows) / len(rows), 1),
                       "max_temperature": round(max(r.temperature for r in rows), 1),
                       "min_temperature": round(min(r.temperature for r in rows), 1),
                       "dominant_condition": Counter(r.condition for r in rows).most_common(1)[0][0],
                       "observations": len(rows)})
    return result


def weather_trends(days=7):
    summaries = daily_summary(days)
    grouped = defaultdict(list)
    for item in summaries:
        grouped[item["city"]].append({"date": item["date"], "temperature": item["average_temperature"]})
    return [{"city": city, "points": points} for city, points in grouped.items()]


def start_scheduler(app):
    global _scheduler_started
    with _scheduler_lock:
        if _scheduler_started:
            return
        _scheduler_started = True

    def loop():
        while True:
            with app.app_context():
                fetch_and_store_weather()
            time.sleep(app.config["FETCH_INTERVAL"])

    threading.Thread(target=loop, name="weather-poller", daemon=True).start()
