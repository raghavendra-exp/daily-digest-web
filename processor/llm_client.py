import logging
import json
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from config import OPENAI_API_KEY, OPENAI_MODEL

logger = logging.getLogger(__name__)

_openai_client = None

def get_openai_client():
    global _openai_client
    if _openai_client is None and OPENAI_API_KEY:
        from openai import OpenAI
        _openai_client = OpenAI(api_key=OPENAI_API_KEY)
    return _openai_client

@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=2, max=10),
    reraise=True
)
def call_llm(system_prompt: str, user_prompt: str, temperature: float = 0.3) -> str:
    """
    Calls the configured LLM (gpt-5-mini) with exponential backoff retries.
    """
    client = get_openai_client()
    if not client:
        raise ValueError("OpenAI client not initialized (missing OPENAI_API_KEY).")
        
    logger.info("Calling LLM model: %s", OPENAI_MODEL)
    response = client.chat.completions.create(
        model=OPENAI_MODEL,
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt}
        ],
        temperature=temperature
    )
    return response.choices[0].message.content.strip()

def is_llm_available() -> bool:
    """Returns True if an LLM key is configured."""
    return bool(OPENAI_API_KEY)
