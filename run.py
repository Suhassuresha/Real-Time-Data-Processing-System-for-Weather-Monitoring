"""Run the project even though its GitHub repository name contains hyphens."""
import argparse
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

app_module = importlib.import_module(f"{PACKAGE}.app")

parser = argparse.ArgumentParser(description="Run the Weather Monitoring dashboard")
parser.add_argument("--no-fetch", action="store_true", help="Disable automatic background polling")
parser.add_argument("--host", default=os.getenv("HOST", "127.0.0.1"))
parser.add_argument("--port", type=int, default=int(os.getenv("PORT", "5000")))
args = parser.parse_args()

app = app_module.create_app(start_background=not args.no_fetch)
app.run(host=args.host, port=args.port, debug=False, use_reloader=False)
