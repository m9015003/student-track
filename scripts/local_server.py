"""Run student-track locally with plain Python and SQLite (no Cloudflare needed).

    uv run --no-project --with "fastapi<0.142" --with uvicorn python scripts/local_server.py

Then open http://localhost:8000. The setup code is "local-setup".
Data is stored in local.db in the project folder.
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import uvicorn  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

import worker  # noqa: E402
from db import SQLiteDatabase  # noqa: E402

db_path = os.environ.get("STUDENT_TRACK_DB", str(ROOT / "local.db"))
fresh = not Path(db_path).exists() or db_path == ":memory:"
database = SQLiteDatabase(db_path)
if fresh:
    database.apply_schema((ROOT / "migrations" / "0001_init.sql").read_text())

worker.app.state.db = database
worker.app.state.settings = {"SETUP_CODE": os.environ.get("SETUP_CODE", "local-setup"), "UTC_OFFSET_HOURS": "8"}
worker.app.mount("/", StaticFiles(directory=ROOT / "public", html=True), name="static")

if __name__ == "__main__":
    uvicorn.run(worker.app, host="127.0.0.1", port=int(os.environ.get("PORT", "8000")))
