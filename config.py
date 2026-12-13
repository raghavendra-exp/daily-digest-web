import os
from pathlib import Path
import pytz

BASE_DIR = Path(__file__).resolve().parent

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "").strip()
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-5-mini").strip()

TIMEZONE_NAME = os.getenv("TIMEZONE", "Asia/Kolkata").strip()
try:
    APP_TIMEZONE = pytz.timezone(TIMEZONE_NAME)
except Exception:
    APP_TIMEZONE = pytz.timezone("Asia/Kolkata")

STATE_DIR = BASE_DIR / "state"
DOCS_DATA_DIR = BASE_DIR / "data"

STATE_DIR.mkdir(parents=True, exist_ok=True)
DOCS_DATA_DIR.mkdir(parents=True, exist_ok=True)
