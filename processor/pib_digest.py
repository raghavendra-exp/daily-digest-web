import json
import logging
import re
from datetime import datetime
from config import APP_TIMEZONE
from processor.llm_client import call_llm, is_llm_available

logger = logging.getLogger(__name__)


def build_pib_payload(pib_items: list) -> dict:
    """
    Processes scraped PIB items into a structured payload for both Telegram and the website.
    """
    if not pib_items:
        return {"items": [], "highlights": []}

    if is_llm_available():
        try:
            return _summarize_pib_via_llm(pib_items)
        except Exception as e:
            logger.error("LLM PIB summarization failed: %s. Using structured fallback.", e)

    return _summarize_pib_fallback(pib_items)


def _summarize_pib_via_llm(pib_items: list) -> dict:
    """Uses gpt-5-mini to select and summarize the most exam-relevant PIB press releases."""
    system_prompt = (
        "You are an expert Indian current-affairs and banking-exam analyst summarizing official Press Information Bureau (PIB) releases.\n"
        "From the provided list of PIB items, pick up to 7 most impactful releases for UPSC, Banking, and SSC aspirants (prioritizing Economy, Finance, Governance, Defence, Science & Tech, and International).\n"
        "Return ONLY a valid JSON object with key 'highlights': an array of objects with keys:\n"
        "- 'title': crisp headline\n"
        "- 'category': one of Economy & Finance, Governance & Policy, Defence & Security, Science & Tech, International, Agriculture & Environment, National Affairs\n"
        "- 'ministry': issuing ministry or Press Information Bureau\n"
        "- 'summary': concise 1-2 line exam-focused summary\n"
        "- 'url': original URL\n"
    )
    context_str = json.dumps(pib_items[:12], indent=2, ensure_ascii=False)
    response_text = call_llm(system_prompt, f"Today's PIB Releases:\n{context_str[:6000]}", temperature=0.2)
    cleaned = re.sub(r"```json\s*", "", response_text)
    cleaned = re.sub(r"```\s*", "", cleaned).strip()
    parsed = json.loads(cleaned)
    highlights = parsed.get("highlights", [])
    if not highlights:
        return _summarize_pib_fallback(pib_items)
    return {
        "items": pib_items,
        "highlights": highlights[:7],
    }


def _summarize_pib_fallback(pib_items: list) -> dict:
    """Ranks PIB items prioritizing Economy & Governance, and formats clean summaries."""
    priority_order = {
        "Economy & Finance": 0,
        "Governance & Policy": 1,
        "International": 2,
        "Science & Tech": 3,
        "Defence & Security": 4,
        "Agriculture & Environment": 5,
        "National Affairs": 6,
    }
    ranked = sorted(
        pib_items,
        key=lambda x: priority_order.get(x.get("category", "National Affairs"), 99),
    )
    highlights = []
    for item in ranked[:7]:
        highlights.append({
            "title": item.get("title", ""),
            "category": item.get("category", "National Affairs"),
            "ministry": item.get("ministry", "Press Information Bureau"),
            "summary": item.get("summary", ""),
            "url": item.get("url", ""),
        })
    return {
        "items": pib_items,
        "highlights": highlights,
    }


def format_pib_message(date_str: str, payload: dict) -> str:
    """Formats the PIB Official Feeds digest message for Telegram."""
    highlights = payload.get("highlights", [])
    if not highlights:
        return ""

    lines = [
        "🏛️ PIB OFFICIAL FEEDS — GOVT OF INDIA",
        f"📅 {date_str}",
        "━━━━━━━━━━━━━━━━━━",
        "",
        "📌 TOP PRESS RELEASES:",
    ]

    for idx, item in enumerate(highlights[:7], 1):
        title = item.get("title", "").strip()
        category = item.get("category", "National Affairs")
        ministry = item.get("ministry", "Press Information Bureau")
        summary = item.get("summary", "").strip()
        url = item.get("url", "").strip()

        lines.append(f"{idx}. {title}")
        tag = f"{category} | {ministry}" if ministry and ministry != "Press Information Bureau" else category
        lines.append(f"   🏷️ {tag}")
        if summary and summary.lower() != title.lower():
            lines.append(f"   {summary}")
        if url:
            lines.append(f"   🔗 {url}")
        lines.append("")

    return "\n".join(lines).strip()


def process_pib_feeds(pib_items: list, date_str: str = None) -> tuple:
    """
    Processes PIB releases and returns (telegram_message, structured_payload).
    """
    if not date_str:
        date_str = datetime.now(APP_TIMEZONE).strftime("%A, %d %B %Y")

    payload = build_pib_payload(pib_items)
    message = format_pib_message(date_str, payload)
    return message, payload
