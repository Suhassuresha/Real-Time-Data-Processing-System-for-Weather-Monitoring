from datetime import date, timezone

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class WeatherObservation(db.Model):
    __tablename__ = "weather_observations"

    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(80), nullable=False, index=True)
    observed_at = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    temperature = db.Column(db.Float, nullable=False)
    feels_like = db.Column(db.Float, nullable=False)
    humidity = db.Column(db.Integer, nullable=False)
    wind_speed = db.Column(db.Float, nullable=False)
    condition = db.Column(db.String(120), nullable=False)
    icon = db.Column(db.String(12), nullable=True)

    def serialize(self):
        observed_at = self.observed_at
        if observed_at.tzinfo is None:
            observed_at = observed_at.replace(tzinfo=timezone.utc)
        return {
            "city": self.city,
            "observed_at": observed_at.isoformat(),
            "temperature": self.temperature,
            "feels_like": self.feels_like,
            "humidity": self.humidity,
            "wind_speed": self.wind_speed,
            "condition": self.condition,
            "icon": self.icon,
        }


class WeatherSummary(db.Model):
    """Legacy table retained so existing installations can keep their data."""
    __tablename__ = "weather_summary"
    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(50), nullable=False)
    date = db.Column(db.Date, nullable=False)
    avg_temp = db.Column(db.Float, nullable=False)
    max_temp = db.Column(db.Float, nullable=False)
    min_temp = db.Column(db.Float, nullable=False)
    condition = db.Column(db.String(50), nullable=False)
    humidity = db.Column(db.Float, nullable=False)
    wind_speed = db.Column(db.Float, nullable=False)


class WeatherTrends(db.Model):
    __tablename__ = "weather_trends"
    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(50), nullable=False)
    trend_date = db.Column(db.Date, nullable=False)
    avg_temp = db.Column(db.Float, nullable=False)
    condition = db.Column(db.String(50), nullable=False)


class DailySummary(db.Model):
    __tablename__ = "daily_summary"
    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(80), nullable=False)
    date = db.Column(db.Date, default=date.today, nullable=False)
    avg_temp = db.Column(db.Float, nullable=False)
    max_temp = db.Column(db.Float, nullable=False)
    min_temp = db.Column(db.Float, nullable=False)
    condition = db.Column(db.String(120), nullable=False)


class AlertThreshold(db.Model):
    __tablename__ = "alert_thresholds"
    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(80), nullable=False, unique=True, index=True)
    max_temp = db.Column(db.Float, nullable=False)
    min_temp = db.Column(db.Float, nullable=True)
    condition = db.Column(db.String(100), nullable=True)


class Alert(db.Model):
    __tablename__ = "alerts"
    id = db.Column(db.Integer, primary_key=True)
    city = db.Column(db.String(80), nullable=False, index=True)
    message = db.Column(db.String(255), nullable=False)
    timestamp = db.Column(db.DateTime, server_default=db.func.current_timestamp(), nullable=False)

    def serialize(self):
        return {"id": self.id, "city": self.city, "message": self.message,
                "timestamp": self.timestamp.isoformat()}
