import logging
import requests
import feedparser
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

logger = logging.getLogger(__name__)

HINDU_RSS_URL = "https://www.thehindu.com/opinion/editorial/feeder/default.rss"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True
)
def fetch_hindu_editorial() -> dict:
    """
    Scrapes the latest editorial from The Hindu RSS feed and article page.
    Returns:
        dict with keys: 'newspaper', 'title', 'url', 'published', 'text'
    """
    logger.info("Fetching The Hindu RSS feed from %s", HINDU_RSS_URL)
    resp = requests.get(HINDU_RSS_URL, headers=HEADERS, timeout=15)
    resp.raise_for_status()
    
    feed = feedparser.parse(resp.content)
    if not feed.entries:
        raise ValueError("No editorial entries found in The Hindu RSS feed")
        
    latest_entry = feed.entries[0]
    title = latest_entry.get("title", "The Hindu Editorial")
    url = latest_entry.get("link", "")
    published = latest_entry.get("published", "")
    
    logger.info("Latest The Hindu Editorial: '%s' (%s)", title, url)
    
    article_resp = requests.get(url, headers=HEADERS, timeout=15)
    article_resp.raise_for_status()
    
    soup = BeautifulSoup(article_resp.text, "html.parser")
    
    # Extract body content from known containers
    content_paragraphs = []
    
    # Try itemprop="articleBody"
    body_div = soup.find(attrs={"itemprop": "articleBody"})
    if not body_div:
        body_div = soup.find("div", class_=lambda c: c and any(k in c.lower() for k in ["article-body", "articlebodycontent", "story-body", "content-body"]))
        
    skip_prefixes = ("Subscribed with", "e-Paper", "Account subscription", "THE HINDU", "Published-", "Updated-")
    if body_div:
        for p in body_div.find_all("p"):
            text = p.get_text(strip=True)
            if len(text) > 40 and not text.startswith(skip_prefixes):
                content_paragraphs.append(text)
    else:
        # Fallback to general paragraphs
        for p in soup.find_all("p"):
            text = p.get_text(strip=True)
            if len(text) > 60 and not text.startswith(skip_prefixes):
                content_paragraphs.append(text)
                
    full_text = "\n\n".join(content_paragraphs)
    
    if not full_text:
        # Fallback to summary if article parsing yields no paragraphs
        summary = latest_entry.get("summary", "")
        clean_summary = BeautifulSoup(summary, "html.parser").get_text(strip=True)
        full_text = clean_summary or title
        
    return {
        "newspaper": "THE HINDU",
        "title": title,
        "url": url,
        "published": published,
        "text": full_text
    }
