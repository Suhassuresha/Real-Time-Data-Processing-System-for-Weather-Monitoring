# Skywatch Weather Monitoring

A small Flask dashboard and JSON API for collecting and monitoring current weather in Indian cities. Readings are appended to SQLite, so daily summaries and trend charts reflect the observations the app has actually collected.

## Features

- Current temperature, feels-like temperature, humidity, wind, and conditions for six cities.
- Configurable background polling and manual refresh.
- Timestamped observation history with daily minimum, average, maximum, and dominant condition.
- Daily average temperature trends for a selected period.
- Per-city high/low temperature and condition rules, with recent matching alerts.
- Responsive dashboard that displays provider and configuration errors.
- Existing `/weather_summary`, `/daily_summary`, `/check_alerts`, and `/weather_trends` routes remain available.

## Requirements

Python 3.10 or later and an active OpenWeatherMap API key.

```bash
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Create a `.env` file in this directory:

```dotenv
API_KEY=your_openweathermap_api_key
DATABASE_URL=sqlite:///realdata.db
FETCH_INTERVAL=300
CITIES=Delhi,Mumbai,Chennai,Bengaluru,Kolkata,Hyderabad
```

Keep `.env` private. `FETCH_INTERVAL` is in seconds and is clamped to 30 seconds through 24 hours. The default database is a local SQLite file.

## Run

```bash
python run.py
```

Open <http://127.0.0.1:5000>. The app creates its tables on startup and begins polling in the background. Use `python run.py --no-fetch` to run without background polling; the dashboard’s Refresh data button still performs a manual fetch. Optional flags: `--host` and `--port`.

The polling thread is intended for local, single-process use. For a multi-worker deployment, run the scheduler as a separate process and start the Flask app without `start_background`.

## API

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/api/health` | App and provider configuration status |
| `GET` | `/api/weather` | Latest stored reading for each city |
| `POST` | `/api/weather/refresh` | Fetch and save current readings |
| `GET` | `/api/history?city=Delhi&days=7` | Timestamped observations, up to 90 days |
| `GET` | `/api/daily-summary?days=7` | Daily aggregates from observations |
| `GET` | `/api/trends?days=7` | Per-city daily average series |
| `GET` | `/api/alerts` | Latest 100 alerts |
| `DELETE` | `/api/alerts` | Clear alert records |
| `GET` / `PUT` | `/api/thresholds` | List or save a city rule |
| `DELETE` | `/api/thresholds/<city>` | Remove a city rule |

Example rule:

```bash
curl -X PUT http://127.0.0.1:5000/api/thresholds \
  -H 'Content-Type: application/json' \
  -d '{"city":"Delhi","max_temp":38,"min_temp":5,"condition":"storm"}'
```

Successful readings are stored as observations. Failed provider requests are reported to the dashboard, and a rejected or inactive API key is identified without exposing the key in logs or responses. Alert repeats for the same city/message are suppressed for six hours.

## Data and upgrades

The app adds a `weather_observations` table on startup and leaves the old `weather_summary` table in place so existing databases remain readable. Historical trend data starts accumulating after launch; old single-row daily records are not treated as timestamped observations.

## Search weather worldwide

Use **Search any city** in the overview to look up a city outside the monitored list. Enter a city name and, when useful, its two-letter country code (for example `Tokyo, JP` or `Paris, FR`). Results update the featured weather panel with the city's current temperature, condition, feels-like temperature, humidity, wind, and local time. One-off searches are not added to the saved monitoring list or alert rules.

The lookup endpoint is `GET /api/weather/search?q=Tokyo%2C%20JP`.

## Deploy to Vercel

The repository includes a Flask WSGI entry point in `index.py` and Vercel settings in `vercel.json`. Import the repository into Vercel and set `API_KEY` in the project's Environment Variables to an active OpenWeatherMap key. Do not commit `.env` or the key to GitHub. The application disables the local background polling thread on Vercel; use the dashboard refresh or city search to fetch live weather.

For a quick demo, the Vercel deployment uses a temporary SQLite database under `/tmp`. Vercel instances can be replaced or scaled independently, so historical readings and alert rules are not durable there. Set `DATABASE_URL` to a managed PostgreSQL database before relying on saved history or alerts.

Live dashboard: to be added after the first deployment.
