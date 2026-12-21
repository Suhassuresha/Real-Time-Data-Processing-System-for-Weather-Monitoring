import os

from dotenv import load_dotenv

load_dotenv()


def load_config():
    interval = _positive_int(os.getenv("FETCH_INTERVAL", "300"), 300)
    raw_cities = os.getenv("CITIES", "Delhi,Mumbai,Chennai,Bengaluru,Kolkata,Hyderabad")
    cities = [city.strip() for city in raw_cities.split(",") if city.strip()]
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        # Vercel's function filesystem is ephemeral; keep the demo usable per warm instance.
        # Set DATABASE_URL to managed Postgres when durable history is required.
        database_url = "sqlite:////tmp/skywatch-weather.db" if os.getenv("VERCEL") else "sqlite:///realdata.db"
    return {
        "OPENWEATHER_API_KEY": os.getenv("API_KEY", "").strip(),
        "SQLALCHEMY_DATABASE_URI": database_url,
        "SQLALCHEMY_TRACK_MODIFICATIONS": False,
        "FETCH_INTERVAL": interval,
        "CITIES": cities,
        "JSON_SORT_KEYS": False,
    }


def _positive_int(value, fallback):
    try:
        return max(30, min(86400, int(value)))
    except (TypeError, ValueError):
        return fallback
