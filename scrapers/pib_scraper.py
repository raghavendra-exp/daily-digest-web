import html
import logging
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
import feedparser
import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

PIB_ALL_REL_URL = "https://pib.gov.in/allRel.aspx?reg=3&lang=1"
PIB_RSS_URL = "https://pib.gov.in/RssMain.aspx?ModId=6&Lang=1"
PIB_GNEWS_URL = "https://news.google.com/rss/search?q=site:pib.gov.in+when:3d&hl=en-IN&gl=IN&ceid=IN:en"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-IN,en;q=0.9",
}

CATEGORY_KEYWORDS = {
    "Economy & Finance": [
        "rbi", "finance", "bank", "gst", "tax", "sebi", "gdp", "inflation", "budget",
        "trade", "export", "import", "msme", "epfo", "niti", "rupee", "credit", "fiscal",
        "tariff", "commerce", "customs", "revenue", "dri", "investment", "economy"
    ],
    "Governance & Policy": [
        "cabinet", "ministry", "bill", "parliament", "scheme", "yojana", "mission",
        "policy", "guideline", "act", "commission", "governance", "election", "digital",
        "aadhaar", "judiciary", "supreme court", "portal"
    ],
    "Defence & Security": [
        "defence", "army", "navy", "air force", "drdo", "missile", "exercise",
        "border", "coast guard", "security", "crpf", "bsf", "ins ", "tejas"
    ],
    "Science & Tech": [
        "isro", "space", "satellite", "ai", "artificial intelligence", "quantum",
        "semiconductor", "research", "innovation", "biotech", "tech", "solar", "hydrogen"
    ],
    "International": [
        "bilateral", "summit", "treaty", "mou", "foreign", "diplomacy", "un ",
        "g20", "brics", "prime minister’s visit", "prime minister's visit", "joint statement"
    ],
    "Agriculture & Environment": [
        "farmer", "kisan", "crop", "agriculture", "climate", "forest", "wildlife",
        "environment", "renewable", "river", "water", "jal", "methane", "solar"
    ],
}


def classify_pib_category(title: str, ministry: str = "") -> str:
    """Classifies a PIB release into an exam-relevant category using whole-word matching."""
    combined = f"{title} {ministry}".lower()
    for cat, keywords in CATEGORY_KEYWORDS.items():
        for kw in keywords:
            pattern = r"\b" + re.escape(kw.strip()) + r"\b"
            if re.search(pattern, combined):
                return cat
    return "National Affairs"


def _clean_text(raw: str) -> str:
    if not raw:
        return ""
    text = BeautifulSoup(raw, "html.parser").get_text(" ", strip=True)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


@retry(stop=stop_after_attempt(2), wait=wait_exponential(multiplier=1, min=1, max=5), reraise=True)
def _get_url(url: str, timeout: int = 15) -> requests.Response:
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    return resp


def _fetch_pib_all_releases() -> list:
    """Scrapes official English releases from pib.gov.in/allRel.aspx?reg=3&lang=1."""
    items = []
    try:
        logger.info("Scraping PIB English All Releases: %s", PIB_ALL_REL_URL)
        resp = _get_url(PIB_ALL_REL_URL)
        soup = BeautifulSoup(resp.text, "html.parser")

        content_area = soup.find("div", class_="content-area") or soup
        current_ministry = "Government of India"

        for el in content_area.find_all(["h3", "a"]):
            if el.name == "h3":
                heading = _clean_text(el.get_text())
                if heading and len(heading) > 3:
                    current_ministry = heading
            elif el.name == "a":
                href = el.get("href", "").strip()
                title = _clean_text(el.get_text())
                if "PressRelease" in href and len(title) > 15:
                    if not href.startswith("http"):
                        href = "https://pib.gov.in/" + href.lstrip("/")
                    items.append({
                        "source": "PIB Official",
                        "ministry": current_ministry,
                        "category": classify_pib_category(title, current_ministry),
                        "title": title,
                        "summary": f"Official PIB release ({current_ministry}).",
                        "url": href,
                        "published": "",
                        "language": "en",
                    })
        logger.info("Fetched %d English releases from PIB allRel.aspx", len(items))
    except Exception as e:
        logger.warning("Failed to scrape PIB allRel.aspx: %s", e)
    return items


def _fetch_pib_google_news() -> list:
    """Fetches recent English PIB press releases via Google News RSS."""
    items = []
    try:
        logger.info("Fetching PIB English RSS via Google News: %s", PIB_GNEWS_URL)
        resp = _get_url(PIB_GNEWS_URL)
        feed = feedparser.parse(resp.content)

        parsed_entries = []
        for entry in feed.entries[:40]:
            raw_title = _clean_text(entry.get("title", ""))
            title = re.sub(r"\s*-\s*Press Information Bureau.*$", "", raw_title, flags=re.IGNORECASE).strip()
            if not title or len(title) < 15:
                continue

            pub_str = entry.get("published", "")
            sort_ts = 0.0
            if pub_str:
                try:
                    sort_ts = parsedate_to_datetime(pub_str).timestamp()
                except Exception:
                    sort_ts = 0.0

            summary = _clean_text(entry.get("summary", ""))
            summary = re.sub(r"\s*Press Information Bureau\s*$", "", summary, flags=re.IGNORECASE).strip()
            if not summary or summary.lower() == title.lower():
                summary = f"Press Information Bureau (Govt of India) update on {title}."

            parsed_entries.append((sort_ts, {
                "source": "PIB Official",
                "ministry": "Press Information Bureau",
                "category": classify_pib_category(title),
                "title": title,
                "summary": summary,
                "url": entry.get("link", ""),
                "published": pub_str,
                "language": "en",
            }))

        parsed_entries.sort(key=lambda x: -x[0])
        items = [item for _, item in parsed_entries[:15]]
        logger.info("Fetched %d English PIB entries via Google News RSS", len(items))
    except Exception as e:
        logger.warning("Failed to fetch Google News PIB RSS: %s", e)
    return items


def _fetch_pib_direct_rss() -> list:
    """Fetches PIB direct RSS feed (handles BOM and XML control chars cleanly)."""
    items = []
    try:
        logger.info("Fetching direct PIB RSS: %s", PIB_RSS_URL)
        resp = _get_url(PIB_RSS_URL)
        raw_text = resp.content.decode("utf-8-sig", errors="replace")
        clean_xml = re.sub(r"[\x00-\x08\x0B\x0C\x0E-\x1F]", "", raw_text)
        root = ET.fromstring(clean_xml.encode("utf-8"))

        for elem in root.findall(".//item")[:15]:
            title = _clean_text(elem.findtext("title", ""))
            link = (elem.findtext("link", "") or "").strip()
            desc = _clean_text(elem.findtext("description", ""))
            pub = (elem.findtext("pubDate", "") or "").strip()
            if not title or len(title) < 10:
                continue

            # Detect whether title is primarily ASCII/English
            ascii_ratio = sum(1 for ch in title if ord(ch) < 128) / max(len(title), 1)
            lang = "en" if ascii_ratio > 0.7 else "hi"

            items.append({
                "source": "PIB Direct RSS",
                "ministry": "Press Information Bureau",
                "category": classify_pib_category(title),
                "title": title,
                "summary": desc or f"Official PIB release: {title}",
                "url": link,
                "published": pub,
                "language": lang,
            })
        logger.info("Fetched %d entries from direct PIB RSS", len(items))
    except Exception as e:
        logger.warning("Failed to fetch direct PIB RSS: %s", e)
    return items


def fetch_pib_feeds(max_items: int = 12) -> list:
    """
    Aggregates PIB press releases across official English portal, Google News PIB RSS,
    and direct PIB RSS. Prioritizes English releases and deduplicates by title.
    """
    combined = []
    combined.extend(_fetch_pib_all_releases())
    combined.extend(_fetch_pib_google_news())

    # Include direct RSS items (English first; Hindi only if English sources yielded very little)
    direct_items = _fetch_pib_direct_rss()
    en_direct = [it for it in direct_items if it.get("language") == "en"]
    combined.extend(en_direct)
    if len(combined) < 5:
        combined.extend(direct_items)

    deduped = []
    seen_titles = set()
    for item in combined:
        norm = re.sub(r"[^a-z0-9\u0900-\u097f]+", "", item["title"].lower())[:60]
        if norm and norm not in seen_titles:
            seen_titles.add(norm)
            deduped.append(item)
        if len(deduped) >= max_items:
            break

    logger.info("Total deduplicated PIB feeds collected: %d", len(deduped))
    return deduped
