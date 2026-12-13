import logging
import re
import requests
import feedparser
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

EXPRESS_FEED_URL = "https://indianexpress.com/section/opinion/editorials/feed/"
EXPRESS_SECTION_URL = "https://indianexpress.com/section/opinion/editorials/"
GOOGLE_NEWS_IE_URL = "https://news.google.com/rss/search?q=site:indianexpress.com/article/opinion/editorials&hl=en-IN&gl=IN&ceid=IN:en"

# Bot / reader headers that avoid datacenter IP blocks on Indian Express
HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=8),
    reraise=True
)
def fetch_express_editorial() -> dict:
    """
    Scrapes the latest editorial from The Indian Express via RSS feed, Google News, or section page.
    Returns:
        dict with keys: 'newspaper', 'title', 'url', 'published', 'text'
    """
    target_link = None
    target_title = None
    published = ""

    # Strategy 1: Direct RSS feed with Googlebot header
    try:
        logger.info("Checking Indian Express RSS feed: %s", EXPRESS_FEED_URL)
        feed_resp = requests.get(EXPRESS_FEED_URL, headers=HEADERS, timeout=15)
        if feed_resp.status_code == 200:
            feed = feedparser.parse(feed_resp.content)
            if feed.entries:
                first = feed.entries[0]
                target_title = first.get("title", "")
                target_link = first.get("link", "")
                published = first.get("published", "")
                logger.info("Found via Indian Express RSS: '%s' (%s)", target_title, target_link)
    except Exception as e:
        logger.warning("Direct RSS feed failed for Indian Express: %s", e)

    # Strategy 2: Google News RSS for Indian Express Editorials
    if not target_link:
        try:
            logger.info("Checking Google News RSS for Indian Express...")
            gn_resp = requests.get(GOOGLE_NEWS_IE_URL, headers=HEADERS, timeout=15)
            if gn_resp.status_code == 200:
                feed = feedparser.parse(gn_resp.content)
                if feed.entries:
                    first = feed.entries[0]
                    target_title = first.get("title", "").replace(" - The Indian Express", "").strip()
                    target_link = first.get("link", "")
                    published = first.get("published", "")
                    logger.info("Found via Google News RSS: '%s'", target_title)
        except Exception as e:
            logger.warning("Google News RSS fallback failed: %s", e)

    # Strategy 3: Direct section page HTML
    if not target_link:
        logger.info("Fetching Indian Express section page: %s", EXPRESS_SECTION_URL)
        resp = requests.get(EXPRESS_SECTION_URL, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/article/opinion/editorials/" in href and not href.endswith("/editorials/"):
                text = a.get_text(strip=True)
                if len(text) > 15:
                    target_link = href
                    target_title = text
                    break

    if not target_link:
        raise ValueError("Could not find latest editorial link in Indian Express feeds or section page")
        
    logger.info("Fetching Indian Express editorial article: %s", target_link)
    art_resp = requests.get(target_link, headers=HEADERS, timeout=15)
    art_resp.raise_for_status()
    
    art_soup = BeautifulSoup(art_resp.text, "html.parser")
    paragraphs = []
    
    story_div = (
        art_soup.find(id="pcl-full-content") or 
        art_soup.find("div", class_=lambda c: c and any(k in c.lower() for k in ["story_details", "full-details", "ev-meter-content"]))
    )
    
    p_tags = story_div.find_all("p") if story_div else art_soup.find_all("p")
    for p in p_tags:
        t = p.get_text(strip=True)
        if len(t) > 40 and not any(t.startswith(skip) for skip in ["Also Read", "Click here to", "Subscribe", "Express Explained"]):
            paragraphs.append(t)
            
    full_text = "\n\n".join(paragraphs)
    if not full_text:
        full_text = target_title
        
    return {
        "newspaper": "THE INDIAN EXPRESS",
        "title": target_title,
        "url": target_link,
        "published": published,
        "text": full_text
    }
