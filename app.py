import logging
import os
from flask import Flask, jsonify, render_template, request
from flask_migrate import Migrate
import requests
from sqlalchemy.engine import make_url

from .config import load_config
from .models import Alert, AlertThreshold, db
from .weather import (daily_summary, fetch_and_store_weather, latest_weather,
                      search_city_weather, start_scheduler, weather_history, weather_trends)


def create_app(start_background=False):
    base_dir = os.path.abspath(os.path.dirname(__file__))
    app = Flask(__name__, static_folder=os.path.join(base_dir, "frontend/static"),
                template_folder=os.path.join(base_dir, "frontend/templates"))
    app.config.update(load_config())
    database_url = make_url(app.config["SQLALCHEMY_DATABASE_URI"])
    if database_url.drivername.startswith("sqlite") and database_url.database not in (None, ":memory:"):
        database_file = os.path.expanduser(database_url.database)
        if not os.path.isabs(database_file):
            database_file = os.path.join(app.instance_path, database_file)
        os.makedirs(os.path.dirname(database_file), exist_ok=True)
    db.init_app(app)
    Migrate(app, db)

    with app.app_context():
        db.create_all()

    if start_background:
        start_scheduler(app)

    @app.get("/")
    def index():
        return render_template("index.html")

    @app.get("/api/health")
    def health():
        return jsonify({"status": "ok", "provider_configured": True, "provider": "Open-Meteo",
                        "cities": app.config["CITIES"], "fetch_interval": app.config["FETCH_INTERVAL"]})

    @app.get("/api/weather")
    def current_weather():
        cities = latest_weather()
        if not cities:
            result = fetch_and_store_weather()
            return jsonify(result)
        return jsonify({"cities": cities, "errors": []})

    @app.get("/api/weather/search")
    def search_weather():
        query = request.args.get("q", "")
        try:
            return jsonify({"city": search_city_weather(query)})
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        except LookupError as exc:
            return jsonify({"error": str(exc)}), 404
        except RuntimeError as exc:
            return jsonify({"error": str(exc)}), 503
        except requests.Timeout:
            return jsonify({"error": "The city weather search timed out. Please try again."}), 504
        except requests.RequestException:
            return jsonify({"error": "The weather provider could not complete the city search."}), 502
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "The weather provider returned incomplete city data."}), 502

    @app.post("/api/weather/refresh")
    def refresh_weather():
        result = fetch_and_store_weather()
        result["cities"] = latest_weather()
        return jsonify(result), (200 if result["cities"] else 503 if result["errors"] else 200)

    @app.get("/api/history")
    def history():
        days = _int_arg("days", default=7, minimum=1, maximum=90)
        city = request.args.get("city")
        return jsonify({"observations": weather_history(city, days), "days": days})

    @app.get("/api/daily-summary")
    def daily():
        days = _int_arg("days", default=1, minimum=1, maximum=90)
        return jsonify({"summaries": daily_summary(days), "days": days})

    @app.get("/api/trends")
    def trends():
        days = _int_arg("days", default=7, minimum=1, maximum=90)
        return jsonify({"trends": weather_trends(days), "days": days})

    @app.get("/api/alerts")
    def alerts():
        rows = Alert.query.order_by(Alert.timestamp.desc()).limit(100).all()
        return jsonify({"alerts": [row.serialize() for row in rows]})

    @app.delete("/api/alerts")
    def clear_alerts():
        Alert.query.delete()
        db.session.commit()
        return jsonify({"cleared": True})

    @app.route("/api/thresholds", methods=["GET", "PUT"])
    def thresholds():
        if request.method == "GET":
            items = AlertThreshold.query.order_by(AlertThreshold.city.asc()).all()
            return jsonify({"thresholds": [{"city": item.city, "max_temp": item.max_temp,
                          "min_temp": item.min_temp, "condition": item.condition} for item in items]})
        body = request.get_json(silent=True) or {}
        city = str(body.get("city", "")).strip()
        try:
            maximum = float(body["max_temp"])
            minimum = None if body.get("min_temp") in (None, "") else float(body["min_temp"])
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": "A valid max_temp is required; min_temp is optional."}), 400
        canonical_cities = {value.casefold(): value for value in app.config["CITIES"]}
        if city.casefold() not in canonical_cities:
            return jsonify({"error": "Choose a city from the configured city list."}), 400
        city = canonical_cities[city.casefold()]
        if not -90 <= maximum <= 65 or (minimum is not None and not -90 <= minimum <= 65):
            return jsonify({"error": "Temperature thresholds must be between -90 and 65°C."}), 400
        if minimum is not None and minimum >= maximum:
            return jsonify({"error": "min_temp must be lower than max_temp."}), 400
        item = AlertThreshold.query.filter_by(city=city).first()
        if item is None:
            item = AlertThreshold(city=city, max_temp=maximum)
            db.session.add(item)
        item.max_temp, item.min_temp = maximum, minimum
        condition = str(body.get("condition", "")).strip()
        if len(condition) > 100:
            db.session.rollback()
            return jsonify({"error": "Condition matching text must be 100 characters or fewer."}), 400
        item.condition = condition or None
        db.session.commit()
        return jsonify({"threshold": {"city": item.city, "max_temp": item.max_temp,
                       "min_temp": item.min_temp, "condition": item.condition}}), 200

    @app.delete("/api/thresholds/<path:city>")
    def delete_threshold(city):
        item = AlertThreshold.query.filter(db.func.lower(AlertThreshold.city) == city.casefold()).first()
        if item is None:
            return jsonify({"error": "Threshold not found."}), 404
        db.session.delete(item)
        db.session.commit()
        return jsonify({"deleted": True})

    # Keep documented routes available for existing clients.
    @app.get("/weather_summary")
    def legacy_weather_summary():
        return jsonify(latest_weather())

    @app.get("/daily_summary")
    def legacy_daily_summary():
        return jsonify(daily_summary(1))

    @app.get("/check_alerts")
    def legacy_alerts():
        return alerts()

    @app.get("/weather_trends")
    def legacy_trends():
        return jsonify(weather_trends(30))

    @app.get("/favicon.ico")
    def favicon():
        return "", 204

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        logging.exception("Internal server error at %s", request.path)
        return jsonify({"error": "The server could not complete the request."}), 500

    return app


def _int_arg(name, default, minimum, maximum):
    try:
        value = int(request.args.get(name, default))
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(maximum, value))
