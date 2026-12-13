import logging
import re
import requests
from bs4 import BeautifulSoup
from tenacity import retry, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

def fetch_rbi_updates() -> list:
    """
    Scrapes the latest press releases and notifications from RBI.
    Returns: list of dicts with title, link, date/type
    """
    url = "https://www.rbi.org.in/Scripts/BS_PressReleaseDisplay.aspx"
    results = []
    try:
        logger.info("Scraping RBI updates from %s", url)
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        
        soup = BeautifulSoup(resp.text, "html.parser")
        
        # Look for table rows containing press releases
        table_rows = soup.find_all("tr")
        for tr in table_rows:
            a_tag = tr.find("a")
            if a_tag and a_tag.get("href"):
                href = a_tag["href"].strip()
                title = a_tag.get_text(strip=True)
                if ("PressRelease" in href or "link2" in a_tag.get("class", [])) and len(title) > 15:
                    if not href.startswith("http"):
                        href = "https://www.rbi.org.in/Scripts/" + href.lstrip("/")
                    results.append({
                        "source": "RBI",
                        "title": title,
                        "url": href
                    })
                    if len(results) >= 10:
                        break
                        
        if not results:
            # Fallback regex
            matches = re.findall(r'<a\s+[^>]*href=[\'"]([^\'"]*(?:PressRelease|\.aspx\?prid=)[^\'"]*)[\'"][^>]*>(.*?)</a>', resp.text, re.IGNORECASE)
            for href, text in matches:
                clean_t = re.sub(r'<[^>]+>', '', text).strip()
                if len(clean_t) > 15:
                    if not href.startswith("http"):
                        href = "https://www.rbi.org.in/Scripts/" + href.lstrip("/")
                    results.append({
                        "source": "RBI",
                        "title": clean_t,
                        "url": href
                    })
                    if len(results) >= 10:
                        break
                        
        logger.info("Fetched %d RBI updates", len(results))
    except Exception as e:
        logger.error("Failed to scrape RBI: %s", e)
    return results

def fetch_et_banking() -> list:
    """
    Scrapes current banking stories from The Economic Times.
    Returns: list of dicts with title, summary, link
    """
    url = "https://economictimes.indiatimes.com/industry/banking/finance"
    results = []
    try:
        logger.info("Scraping Economic Times Banking from %s", url)
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        
        soup = BeautifulSoup(resp.text, "html.parser")
        
        # ET uses article links under /industry/banking/finance/...
        seen_titles = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if "/industry/banking/finance/" in href and href.endswith(".cms"):
                title = a.get_text(strip=True)
                if len(title) > 20 and title not in seen_titles:
                    seen_titles.add(title)
                    if not href.startswith("http"):
                        href = "https://economictimes.indiatimes.com" + href
                    # Find snippet or next sibling paragraph if available
                    snippet = ""
                    parent = a.find_parent(["div", "li"])
                    if parent:
                        p = parent.find("p")
                        if p:
                            snippet = p.get_text(strip=True)
                    results.append({
                        "source": "Economic Times",
                        "title": title,
                        "summary": snippet,
                        "url": href
                    })
                    if len(results) >= 10:
                        break
        logger.info("Fetched %d Economic Times banking stories", len(results))
    except Exception as e:
        logger.error("Failed to scrape Economic Times: %s", e)
    return results

def fetch_bs_banking() -> list:
    """
    Scrapes banking news from Business Standard.
    Returns: list of dicts with title, summary, link
    """
    url = "https://www.business-standard.com/finance/banking"
    results = []
    try:
        logger.info("Scraping Business Standard Banking from %s", url)
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
        
        soup = BeautifulSoup(resp.text, "html.parser")
        
        seen_titles = set()
        for a in soup.find_all("a", href=True):
            href = a["href"]
            if any(k in href for k in ["/finance/news/", "/finance/banking/"]) and href.endswith(".html"):
                title = a.get_text(strip=True)
                if len(title) > 20 and title not in seen_titles:
                    seen_titles.add(title)
                    if not href.startswith("http"):
                        href = "https://www.business-standard.com" + href
                    snippet = ""
                    parent = a.find_parent(["div", "article", "li"])
                    if parent:
                        p = parent.find("p")
                        if p:
                            snippet = p.get_text(strip=True)
                    results.append({
                        "source": "Business Standard",
                        "title": title,
                        "summary": snippet,
                        "url": href
                    })
                    if len(results) >= 10:
                        break
        logger.info("Fetched %d Business Standard banking stories", len(results))
    except Exception as e:
        logger.error("Failed to scrape Business Standard: %s", e)
    return results

def fetch_all_banking_sources() -> dict:
    """
    Fetches banking data across all three sources.
    Continues with available sources if any fails.
    """
    rbi_updates = fetch_rbi_updates()
    et_stories = fetch_et_banking()
    bs_stories = fetch_bs_banking()
    
    return {
        "rbi": rbi_updates,
        "economic_times": et_stories,
        "business_standard": bs_stories
    }
