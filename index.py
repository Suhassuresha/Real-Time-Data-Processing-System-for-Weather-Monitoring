"""Vercel WSGI entry point for the Flask weather dashboard."""
import importlib
import os
import sys
import types

ROOT = os.path.dirname(os.path.abspath(__file__))
PACKAGE = "weather_monitoring"
package = types.ModuleType(PACKAGE)
package.__path__ = [ROOT]
package.__package__ = PACKAGE
sys.modules[PACKAGE] = package

app = importlib.import_module(f"{PACKAGE}.app").create_app(start_background=False)
