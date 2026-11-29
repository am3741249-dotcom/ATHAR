import re
import unicodedata

ARABIC_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
WHITESPACE_RE = re.compile(r"\s+")
COURSE_CODE_CLEAN_RE = re.compile(r"[^A-Z0-9\u0621-\u064A]+")


def normalize_text(value: str | None) -> str:
    """Normalize Arabic and English text for deterministic comparison and search."""
    if not value:
        return ""
    text = unicodedata.normalize("NFKC", value).strip()
    text = ARABIC_DIACRITICS_RE.sub("", text)
    # Unify common Arabic letter variants
    text = (
        text.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
    )
    text = text.lower()
    text = WHITESPACE_RE.sub(" ", text).strip()
    return text


def normalize_course_code(code: str | None) -> str:
    """Normalize course code (e.g. 'IT - 101' -> 'IT101')."""
    if not code:
        return ""
    cleaned = unicodedata.normalize("NFKC", code).upper().strip()
    return COURSE_CODE_CLEAN_RE.sub("", cleaned)
