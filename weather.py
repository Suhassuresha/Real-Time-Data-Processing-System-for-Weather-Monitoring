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
    api_key = current_app.config.get("OPENWEATHER_API_KEY")
    if not api_key:
        return {"cities": [], "errors": ["OpenWeatherMap API key is missing. Add API_KEY to .env and restart."]}

    cities, errors = [], []
    for city in configured_cities():
        try:
            response = requests.get(WEATHER_URL, params={"q": city, "appid": api_key, "units": "metric"}, timeout=12)
            if response.status_code == 401:
                errors.append("OpenWeatherMap rejected the API key (401). Check that it is valid and active.")
                break
            if response.status_code == 404:
                errors.append(f"OpenWeatherMap could not find {city}.")
                continue
            response.raise_for_status()
            data = response.json()
            main = data["main"]
            condition = data["weather"][0]
            reading = {
                "city": city,
                "observed_at": datetime.utcfromtimestamp(data.get("dt", time.time())),
                "temperature": float(main["temp"]),
                "feels_like": float(main.get("feels_like", main["temp"])),
                "humidity": int(main["humidity"]),
                "wind_speed": float(data.get("wind", {}).get("speed", 0)),
                "condition": condition.get("description", "Unknown").capitalize(),
                "icon": condition.get("icon"),
            }
            db.session.add(WeatherObservation(**reading))
            _alert_for(city, reading)
            cities.append({**reading, "observed_at": reading["observed_at"].isoformat()})
        except requests.Timeout:
            errors.append(f"Weather request timed out for {city}.")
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
    api_key = current_app.config.get("OPENWEATHER_API_KEY")
    if not api_key:
        raise RuntimeError("OpenWeatherMap API key is not configured.")
    response = requests.get(WEATHER_URL, params={"q": query, "appid": api_key, "units": "metric"}, timeout=12)
    if response.status_code == 404:
        raise LookupError(f"Could not find ‘{query}’. Try adding a country code, such as ‘Paris, FR’.")
    response.raise_for_status()
    data = response.json()
    main = data["main"]
    condition = data["weather"][0]
    return {
        "city": data.get("name", query),
        "country": data.get("sys", {}).get("country", ""),
        "temperature": float(main["temp"]),
        "feels_like": float(main.get("feels_like", main["temp"])),
        "humidity": int(main["humidity"]),
        "wind_speed": float(data.get("wind", {}).get("speed", 0)),
        "condition": condition.get("description", "Unknown").capitalize(),
        "icon": condition.get("icon"),
        "observed_at": datetime.fromtimestamp(data.get("dt", time.time()), timezone.utc).isoformat(),
        "timezone_offset": int(data.get("timezone", 0)),
    }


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
