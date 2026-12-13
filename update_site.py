import logging
import sys
from datetime import datetime
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8")

BASE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE_DIR))

from config import APP_TIMEZONE
from scrapers.hindu_scraper import fetch_hindu_editorial
from scrapers.express_scraper import fetch_express_editorial
from scrapers.pib_scraper import fetch_pib_feeds
from scrapers.banking_scraper import fetch_all_banking_sources
from processor.word_power import extract_editorial_words_with_data
from processor.banking_news import process_banking_news_with_data, is_weekday
from processor.pib_digest import process_pib_feeds
from processor.site_exporter import save_daily_digest_to_site

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("DailyDigestWeb")


def update_site():
    now = datetime.now(APP_TIMEZONE)
    date_key = now.strftime("%Y-%m-%d")
    display_date = now.strftime("%A, %d %B %Y")

    logger.info("Updating Daily Digest Web archive for %s (%s IST)", display_date, now.strftime("%H:%M:%S"))

    word_power_archive = []
    banking_archive = None
    pib_archive = {"items": [], "highlights": []}

    # 1. Word Power (The Hindu & The Indian Express)
    for fetcher, default_name in (
        (fetch_hindu_editorial, "THE HINDU"),
        (fetch_express_editorial, "THE INDIAN EXPRESS"),
    ):
        try:
            ed_data = fetcher()
            if ed_data and isinstance(ed_data, dict):
                _, words = extract_editorial_words_with_data(ed_data, date_str=display_date, record_history=True)
                word_power_archive.append({
                    "newspaper": ed_data.get("newspaper", default_name),
                    "editorial_title": ed_data.get("title", ""),
                    "editorial_url": ed_data.get("url", ""),
                    "words": words,
                })
        except Exception as e:
            logger.error("Editorial fetch failed (%s): %s", default_name, e)

    # 2. PIB Official Feeds
    pib_items = []
    try:
        pib_items = fetch_pib_feeds(max_items=12)
        if pib_items:
            _, pib_archive = process_pib_feeds(pib_items, date_str=display_date)
    except Exception as e:
        logger.error("PIB feed fetch failed: %s", e)

    # 3. India Banking News (Weekdays Only)
    if is_weekday(now):
        try:
            banking_data = fetch_all_banking_sources()
            banking_data["pib_finance"] = [
                {
                    "source": "PIB Finance",
                    "title": it.get("title", ""),
                    "summary": it.get("summary", ""),
                    "url": it.get("url", ""),
                }
                for it in pib_items
                if it.get("category") == "Economy & Finance"
            ]
            _, banking_archive = process_banking_news_with_data(banking_data, date_str=display_date)
        except Exception as e:
            logger.error("Banking news fetch failed: %s", e)
    else:
        logger.info("Weekend (%s): skipping Banking News.", now.strftime("%A"))

    save_daily_digest_to_site(
        date_key=date_key,
        display_date=display_date,
        word_power_sections=word_power_archive,
        banking_section=banking_archive,
        pib_section=pib_archive,
    )
    logger.info("Website archive update completed.")


if __name__ == "__main__":
    update_site()
