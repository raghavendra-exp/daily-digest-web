import logging
import json
import re
import requests
from datetime import datetime
from pathlib import Path
from processor.llm_client import call_llm, is_llm_available
from config import APP_TIMEZONE, STATE_DIR

logger = logging.getLogger(__name__)

NUMBER_EMOJIS = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]

SENT_WORDS_FILE = STATE_DIR / "sent_words.json"

# Arpabet to IPA mapping for accurate pronunciation
ARPABET_MAP = {
    'AA': 'ɑː', 'AA0': 'ɑ', 'AA1': 'ˈɑː', 'AA2': 'ˌɑː',
    'AE': 'æ', 'AE0': 'æ', 'AE1': 'ˈæ', 'AE2': 'ˌæ',
    'AH': 'ʌ', 'AH0': 'ə', 'AH1': 'ˈʌ', 'AH2': 'ˌʌ',
    'AO': 'ɔː', 'AO0': 'ɔ', 'AO1': 'ˈɔː', 'AO2': 'ˌɔː',
    'AW': 'aʊ', 'AW0': 'aʊ', 'AW1': 'ˈaʊ', 'AW2': 'ˌaʊ',
    'AY': 'aɪ', 'AY0': 'aɪ', 'AY1': 'ˈaɪ', 'AY2': 'ˌaɪ',
    'B': 'b', 'CH': 'tʃ', 'D': 'd', 'DH': 'ð',
    'EH': 'ɛ', 'EH0': 'ɛ', 'EH1': 'ˈɛ', 'EH2': 'ˌɛ',
    'ER': 'ɜːr', 'ER0': 'ər', 'ER1': 'ˈɜːr', 'ER2': 'ˌɜːr',
    'EY': 'eɪ', 'EY0': 'eɪ', 'EY1': 'ˈeɪ', 'EY2': 'ˌeɪ',
    'F': 'f', 'G': 'ɡ', 'HH': 'h',
    'IH': 'ɪ', 'IH0': 'ɪ', 'IH1': 'ˈɪ', 'IH2': 'ˌɪ',
    'IY': 'iː', 'IY0': 'i', 'IY1': 'ˈiː', 'IY2': 'ˌiː',
    'JH': 'dʒ', 'K': 'k', 'L': 'l', 'M': 'm', 'N': 'n', 'NG': 'ŋ',
    'OW': 'oʊ', 'OW0': 'oʊ', 'OW1': 'ˈoʊ', 'OW2': 'ˌoʊ',
    'OY': 'ɔɪ', 'OY0': 'ɔɪ', 'OY1': 'ˈɔɪ', 'OY2': 'ˌɔɪ',
    'P': 'p', 'R': 'r', 'S': 's', 'SH': 'ʃ', 'T': 't', 'TH': 'θ',
    'UH': 'ʊ', 'UH0': 'ʊ', 'UH1': 'ˈʊ', 'UH2': 'ˌʊ',
    'UW': 'uː', 'UW0': 'u', 'UW1': 'ˈuː', 'UW2': 'ˌuː',
    'V': 'v', 'W': 'w', 'Y': 'j', 'Z': 'z', 'ZH': 'ʒ'
}

COMMON_WORDS = {
    'about', 'above', 'across', 'action', 'actual', 'after', 'again', 'against', 'almost', 'along',
    'already', 'also', 'although', 'always', 'among', 'another', 'around', 'because', 'before', 'behind',
    'being', 'below', 'between', 'beyond', 'business', 'called', 'cannot', 'center', 'central', 'change',
    'children', 'clear', 'closer', 'common', 'company', 'could', 'country', 'course', 'during', 'early',
    'either', 'enough', 'every', 'everyone', 'example', 'family', 'father', 'figure', 'financial', 'first',
    'follow', 'former', 'forward', 'friend', 'further', 'general', 'giving', 'government', 'great', 'group',
    'having', 'higher', 'himself', 'history', 'however', 'important', 'include', 'including', 'india', 'indian',
    'industry', 'inside', 'instead', 'interest', 'itself', 'latest', 'little', 'longer', 'making', 'market',
    'matter', 'member', 'members', 'middle', 'million', 'minute', 'modern', 'moment', 'months', 'mother',
    'national', 'nature', 'nearly', 'needed', 'neither', 'network', 'never', 'nothing', 'number', 'office',
    'officials', 'often', 'others', 'outside', 'people', 'period', 'person', 'place', 'policy', 'possible',
    'present', 'president', 'problem', 'public', 'rather', 'really', 'recent', 'recently', 'remain', 'remains',
    'report', 'reported', 'result', 'results', 'right', 'second', 'section', 'sector', 'several', 'should',
    'similar', 'simple', 'simply', 'social', 'society', 'someone', 'something', 'sometimes', 'source', 'special',
    'started', 'state', 'states', 'status', 'still', 'strong', 'system', 'taking', 'their', 'theirs', 'themselves',
    'there', 'therefore', 'these', 'thing', 'things', 'think', 'third', 'those', 'though', 'thought', 'three',
    'through', 'today', 'together', 'towards', 'under', 'understand', 'united', 'until', 'various', 'water',
    'where', 'whether', 'which', 'while', 'whose', 'without', 'within', 'world', 'would', 'years', 'yesterday'
}

def to_ipa(arpa_str: str) -> str:
    """Converts Arpabet phonetics from Datamuse into accurate IPA notation."""
    if not arpa_str:
        return ""
    res = []
    stress = ""
    for t in arpa_str.split():
        token = t.upper().strip()
        m = ARPABET_MAP.get(token, token.lower())
        if m.startswith("ˈ") or m.startswith("ˌ"):
            stress = m[0]
            m = m[1:]
        if stress:
            res.append(stress + m)
            stress = ""
        else:
            res.append(m)
    return "".join(res)

def load_sent_words() -> set:
    """Loads previously sent words to avoid repeating words across days."""
    if SENT_WORDS_FILE.exists():
        try:
            with open(SENT_WORDS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                return set(data.get("words", []))
        except Exception:
            return set()
    return set()

def save_sent_words(new_words: list):
    """Saves sent words history (keeping the last 500 words)."""
    sent = load_sent_words()
    for w in new_words:
        sent.add(w.lower())
    # Keep last 500
    words_list = list(sent)[-500:]
    try:
        with open(SENT_WORDS_FILE, "w", encoding="utf-8") as f:
            json.dump({"words": words_list}, f, indent=2)
    except Exception as e:
        logger.warning("Could not save sent words: %s", e)

def extract_editorial_words_with_data(editorial_data: dict, date_str: str = None, record_history: bool = True) -> tuple:
    """
    Extracts 10 sophisticated words from editorial text and returns
    (formatted_telegram_message, structured_words_list).
    """
    newspaper = editorial_data.get("newspaper", "EDITORIAL")
    title = editorial_data.get("title", "")
    text = editorial_data.get("text", "")
    
    if not date_str:
        now = datetime.now(APP_TIMEZONE)
        date_str = now.strftime("%A, %d %B %Y")
        
    words_data = []
    
    if is_llm_available():
        try:
            words_data = _extract_via_llm(newspaper, title, text)
        except Exception as e:
            logger.error("LLM word extraction failed: %s. Falling back to dynamic lexical extractor.", e)
            
    if not words_data or len(words_data) < 10:
        words_data = _extract_dynamic_from_text(text, existing_words=words_data)
        
    final_words = words_data[:10]
    if record_history and final_words:
        save_sent_words([w["word"] for w in final_words])
    
    return format_word_power_message(newspaper, date_str, final_words), final_words


def extract_editorial_words(editorial_data: dict, date_str: str = None) -> str:
    """
    Extracts 10 sophisticated words from editorial text and formats the Telegram message.
    """
    message, _ = extract_editorial_words_with_data(editorial_data, date_str=date_str, record_history=True)
    return message

def _extract_via_llm(newspaper: str, title: str, text: str) -> list:
    """
    Uses gpt-5-mini to extract 10 sophisticated words with full lexical metadata.
    """
    sent_words = list(load_sent_words())[-50:]
    avoid_instruction = f"Do not pick any of these recently used words: {', '.join(sent_words)}." if sent_words else ""
    
    system_prompt = (
        "You are an expert lexicographer and English language educator for competitive civil service and banking aspirants.\n"
        "You will receive an editorial article from an Indian newspaper. Select exactly 10 sophisticated, advanced English words "
        "present in the editorial text.\n"
        f"{avoid_instruction}\n"
        "For each word provide:\n"
        "1. word: exact word (lowercase, base/relevant form)\n"
        "2. ipa: accurate IPA pronunciation inside slashes (e.g. /.../)\n"
        "3. meaning: precise English meaning in the context of the editorial\n"
        "4. synonyms: list of exactly 3 synonyms ordered strictly from common to rare (e.g. ['common', 'intermediate', 'rare'])\n"
        "5. sentence: one high-level professional usage sentence suitable for banking/diplomatic/economic communication.\n"
        "Return ONLY a valid JSON array of 10 objects with keys: 'word', 'ipa', 'meaning', 'synonyms', 'sentence'."
    )
    
    user_prompt = f"Newspaper: {newspaper}\nEditorial Title: {title}\n\nEditorial Text:\n{text[:4000]}"
    
    response_text = call_llm(system_prompt, user_prompt, temperature=0.2)
    cleaned = re.sub(r'```json\s*', '', response_text)
    cleaned = re.sub(r'```\s*', '', cleaned).strip()
    data = json.loads(cleaned)
    if isinstance(data, list) and len(data) >= 10:
        return data
    return []

def _extract_dynamic_from_text(text: str, existing_words: list = None) -> list:
    """
    Dynamically extracts sophisticated words directly from the sentences of the editorial.
    Fetches real definitions, IPA, synonyms, and usage sentences from Datamuse API.
    Guarantees words change every day according to whatever is published.
    """
    result = list(existing_words or [])
    seen_words = {w["word"].lower() for w in result}
    recent_sent_words = load_sent_words()
    
    # Split editorial into sentences
    sentences = re.split(r'(?<=[.!?])\s+', text)
    word_to_sentence = {}
    
    for s in sentences:
        clean_s = s.strip().replace('\n', ' ')
        if len(clean_s) < 25 or clean_s.startswith(("Published-", "Updated-")) or clean_s.count("/") >= 3:
            continue
        words = re.findall(r'\b[a-zA-Z]{6,}\b', clean_s)
        for w in words:
            wl = w.lower()
            if wl not in COMMON_WORDS and wl not in seen_words and wl not in recent_sent_words:
                if wl not in word_to_sentence or len(clean_s) < len(word_to_sentence[wl]):
                    word_to_sentence[wl] = clean_s
                    
    # If too few words due to recent_sent_words filter, allow older words
    if len(word_to_sentence) < 15:
        for s in sentences:
            clean_s = s.strip().replace('\n', ' ')
            if len(clean_s) < 25 or clean_s.startswith(("Published-", "Updated-")) or clean_s.count("/") >= 3:
                continue
            for w in re.findall(r'\b[a-zA-Z]{6,}\b', clean_s):
                wl = w.lower()
                if wl not in COMMON_WORDS and wl not in seen_words:
                    if wl not in word_to_sentence:
                        word_to_sentence[wl] = clean_s

    # Score candidates for vocabulary sophistication
    scored = []
    academic_suffixes = ('ous', 'ism', 'ity', 'able', 'ible', 'ive', 'ence', 'ance', 'tion', 'ate', 'ant', 'ent', 'ment')
    for w, sentence in word_to_sentence.items():
        score = len(w)
        if any(w.endswith(sfx) for sfx in academic_suffixes):
            score += 4
        if len(w) >= 8:
            score += 3
        # Exclude common gerunds or basic past tenses if trivial
        if w.endswith('ing') and len(w) <= 7:
            score -= 2
        scored.append((score, w, sentence))
        
    scored.sort(key=lambda x: -x[0])
    seen_stems = {w[:-1] if w.endswith('s') and len(w) > 5 else w for w in seen_words}
    
    for _, w, s in scored:
        if len(result) >= 10:
            break
        stem = w[:-1] if w.endswith('s') and len(w) > 5 else w
        if stem in seen_stems:
            continue
        details = _fetch_lexical_details(w, s)
        if details:
            result.append(details)
            seen_words.add(w)
            seen_stems.add(stem)

    return result

def _fetch_lexical_details(word: str, sentence: str) -> dict:
    """
    Fetches definition, IPA pronunciation, and 3 synonyms dynamically from Datamuse.
    """
    try:
        r = requests.get(f"https://api.datamuse.com/words?sp={word}&md=d,p,r&max=1", timeout=5)
        if not r.ok or not r.json():
            return None
        item = r.json()[0]
        
        # Pronunciation
        arpa = ""
        for tag in item.get("tags", []):
            if tag.startswith("pron:"):
                arpa = tag.replace("pron:", "").strip()
        ipa = to_ipa(arpa) or word
        
        # Definition
        defs = item.get("defs", [])
        if not defs:
            return None
        clean_def = re.sub(r'^[a-z]+\t', '', defs[0]).strip()
        clean_def = re.sub(r'^\([^\)]+\)\s*', '', clean_def).strip()
        if not clean_def or len(clean_def) < 8:
            return None
            
        # Synonyms
        r_syn = requests.get(f"https://api.datamuse.com/words?rel_syn={word}&max=5", timeout=5)
        syns = []
        for x in (r_syn.json() if r_syn.ok else []):
            w_s = x["word"].lower()
            if w_s != word and w_s not in syns:
                syns.append(w_s)
        if len(syns) < 3:
            r_ml = requests.get(f"https://api.datamuse.com/words?ml={word}&max=8", timeout=5)
            for x in (r_ml.json() if r_ml.ok else []):
                w_ml = x["word"].lower()
                if w_ml not in syns and w_ml != word and len(w_ml) > 3:
                    syns.append(w_ml)
                if len(syns) >= 3:
                    break
        if not syns:
            return None
            
        # Usage sentence from editorial
        clean_s = sentence.strip()
        if len(clean_s) > 175:
            clean_s = clean_s[:172].rstrip() + "..."
            
        return {
            "word": word,
            "ipa": ipa,
            "meaning": clean_def,
            "synonyms": syns[:3],
            "sentence": clean_s
        }
    except Exception:
        return None

def format_word_power_message(newspaper_name: str, date_str: str, words: list) -> str:
    """
    Formats the message strictly according to the specified template:
    📚 WORD POWER — [NEWSPAPER NAME]
    📅 [Today's Date]
    ━━━━━━━━━━━━━━━━━━

    1️⃣ WORD: [word]
    🔊 /[IPA pronunciation]/
    📖 English: [meaning in context]
    🔄 [Synonym 1] | [Synonym 2] | [Synonym 3]
    ✍️ [Professional usage sentence]
    """
    lines = [
        f"📚 WORD POWER — {newspaper_name.upper()}",
        f"📅 {date_str}",
        "━━━━━━━━━━━━━━━━━━",
        ""
    ]
    
    for idx, item in enumerate(words[:10]):
        num_emoji = NUMBER_EMOJIS[idx] if idx < len(NUMBER_EMOJIS) else f"{idx+1}️⃣"
        word = item.get("word", "").upper()
        ipa = item.get("ipa", "").strip("/")
        meaning = item.get("meaning", "").strip()
        synonyms = item.get("synonyms", [])
        if isinstance(synonyms, list):
            syn_str = " | ".join(synonyms)
        else:
            syn_str = str(synonyms)
        sentence = item.get("sentence", "").strip()
        
        lines.append(f"{num_emoji} WORD: {word}")
        lines.append(f"🔊 /{ipa}/")
        lines.append(f"📖 English: {meaning}")
        lines.append(f"🔄 {syn_str}")
        lines.append(f"✍️ {sentence}")
        lines.append("")
        
    return "\n".join(lines).strip()
