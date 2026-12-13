import json
import logging
from datetime import datetime
from pathlib import Path
from config import DOCS_DATA_DIR, APP_TIMEZONE

logger = logging.getLogger(__name__)

DIGEST_JSON_PATH = DOCS_DATA_DIR / "digest.json"
MAX_HISTORY_DAYS = 30


def load_digest_archive(path: Path = DIGEST_JSON_PATH) -> dict:
    """Loads existing website archive JSON or initializes a fresh structure."""
    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                if isinstance(data, dict) and isinstance(data.get("days"), list):
                    return data
        except Exception as e:
            logger.warning("Failed to read existing digest archive (%s): %s", path, e)
    return {
        "updated_at": "",
        "latest_date": "",
        "days": [],
    }


def save_daily_digest_to_site(
    date_key: str,
    display_date: str,
    word_power_sections: list,
    banking_section: dict,
    pib_section: dict,
    path: Path = DIGEST_JSON_PATH,
) -> Path:
    """Upserts the given day's digest into data/digest.json for GitHub Pages."""
    path.parent.mkdir(parents=True, exist_ok=True)
    archive = load_digest_archive(path)

    existing_by_date = {d.get("date"): d for d in archive.get("days", []) if d.get("date")}
    prev_entry = existing_by_date.get(date_key, {})

    entry = {
        "date": date_key,
        "display_date": display_date,
        "generated_at": datetime.now(APP_TIMEZONE).isoformat(),
        "word_power": word_power_sections if word_power_sections else prev_entry.get("word_power", []),
        "banking_news": banking_section if banking_section is not None else prev_entry.get("banking_news"),
        "pib_feeds": pib_section if (pib_section and pib_section.get("highlights")) else prev_entry.get("pib_feeds", {"items": [], "highlights": []}),
    }

    existing_by_date[date_key] = entry
    sorted_days = sorted(existing_by_date.values(), key=lambda d: d.get("date", ""), reverse=True)[:MAX_HISTORY_DAYS]

    payload = {
        "updated_at": datetime.now(APP_TIMEZONE).isoformat(),
        "latest_date": sorted_days[0]["date"] if sorted_days else date_key,
        "days": sorted_days,
    }

    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    logger.info("Updated website archive at %s (%d day(s) stored)", path, len(sorted_days))
    return path
