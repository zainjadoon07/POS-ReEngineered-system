"""Start the POS web app on http://127.0.0.1:5000

First time only, load the legacy sample data:
    python -m migration.migrate_legacy --source ../legacy/data-sample --reset
Then:
    python run.py
"""
import logging
import os

from app import create_app

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
app = create_app()

if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=False)
