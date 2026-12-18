# Real-Time Weather Monitoring

A Flask and SQLite project that fetches current weather from OpenWeatherMap for six Indian cities, stores daily summaries, and exposes JSON endpoints for current conditions, summaries, alerts, and trends.

## Features

- Fetch current temperature, feels-like temperature, humidity, wind speed, and conditions.
- Store weather summaries in SQLite through SQLAlchemy models.
- Calculate daily aggregates and return stored alert and trend data.
- Run a background fetch loop at a configurable interval.

## Requirements and setup

Requirements: Python, pip, and an OpenWeatherMap API key.

```bash
git clone https://github.com/Suhassuresha/Real-Time-Data-Processing-System-for-Weather-Monitoring.git
cd Real-Time-Data-Processing-System-for-Weather-Monitoring
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install Flask Flask-SQLAlchemy Flask-Migrate Flask-Cors python-dotenv requests
```

Set configuration in your environment (or a local `.env` file):

```dotenv
API_KEY=your_openweathermap_api_key
DATABASE_URL=sqlite:///realdata.db
FETCH_INTERVAL=300
```

Keep API keys private and do not commit them. `FETCH_INTERVAL` is in seconds; the default is 300 seconds.

## Run

The Python files use package-relative imports. Rename the cloned directory to a valid Python package name, then run it from the parent directory:

```bash
mv Real-Time-Data-Processing-System-for-Weather-Monitoring weather_monitoring
python -m weather_monitoring.app
```

The Flask app listens on port `5000`. The bundled code starts a background fetch thread when the app module loads.

## JSON endpoints

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/weather_summary` | Fetch and return current weather for configured cities |
| `GET` | `/daily_summary` | Calculate daily aggregates from stored rows |
| `GET` | `/check_alerts` | Return stored alert records |
| `GET` | `/weather_trends` | Return stored trend rows |

Example:

```bash
curl http://127.0.0.1:5000/weather_summary
```

## Repository notes

The Python app references `frontend/templates/` and `frontend/static/`, but those directories are not included in this repository snapshot; the API routes are the available documented interface. The code also relies on SQLite and starts a scheduler thread inside the web process, so configure a single application worker for local use. A production deployment should use an external scheduler and a database setup designed for multiple workers.
