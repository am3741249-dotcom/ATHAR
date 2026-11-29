import re
from dataclasses import dataclass
from decimal import Decimal

import fitz  # PyMuPDF

from app.core.normalization import normalize_course_code, normalize_text

COURSE_LINE_RE = re.compile(
    r"^\s*(?P<code>[A-Z]{2,6}\s*-?\s*\d{2,4}[A-Z]?)\s*[|\-–:]?\s*(?P<rest>.+?)\s*$",
    re.IGNORECASE,
)

STATUS_KEYWORDS: dict[str, tuple[str, ...]] = {
    "passed": ("passed", "completed", "pass", "مجتاز", "مكتمل", "ناجح", "تم اجتيازه"),
    "in_progress": ("in progress", "in_progress", "enrolled", "current", "قيد الدراسة", "مسجل", "حاليًا"),
    "remaining": ("remaining", "pending", "not taken", "متبقي", "لم يدرس"),
}


@dataclass
class ExtractedCourseCandidate:
    raw_code: str | None
    raw_title: str
    raw_credits: Decimal | None
    raw_status: str
    source_page: int
    source_snippet: str
    snippet_verified_in_pdf: bool
    extraction_confidence: Decimal


@dataclass
class PdfExtractionResult:
    page_count: int
    is_scanned_without_text: bool
    pages_text: dict[int, str]
    courses: list[ExtractedCourseCandidate]


def verify_snippet_in_page(snippet: str, page_text: str) -> bool:
    """Anti-hallucination guard: snippet must exist inside the normalized page text."""
    norm_snippet = normalize_text(snippet)
    norm_page = normalize_text(page_text)
    if not norm_snippet or len(norm_snippet) < 4:
        return False
    return norm_snippet in norm_page


def _detect_status(text: str) -> str:
    lowered = normalize_text(text)
    for status_key, keywords in STATUS_KEYWORDS.items():
        for kw in keywords:
            if normalize_text(kw) in lowered:
                return status_key
    return "unknown"


def _extract_credits(text: str) -> tuple[Decimal | None, str]:
    # Look for patterns like "3 cr", "3 credits", "3 ساعات", or isolated number at end/column
    patterns = [
        re.compile(r"\b(\d(?:\.\d)?)\s*(?:cr|credits|credit\s*hours?|hrs?|ساعات|ساعة)\b", re.IGNORECASE),
        re.compile(r"[|]\s*(\d(?:\.\d)?)\s*[|]"),
        re.compile(r"\s(\d(?:\.\d)?)\s*(?:passed|completed|in progress|remaining|مجتاز|مكتمل|قيد الدراسة|متبقي)?\s*$", re.IGNORECASE),
    ]
    for pat in patterns:
        m = pat.search(text)
        if m:
            try:
                val = Decimal(m.group(1))
                if Decimal("0.5") <= val <= Decimal("12"):
                    cleaned = (text[: m.start()] + " " + text[m.end() :]).strip()
                    return val, cleaned
            except Exception:
                pass
    return None, text


def _clean_title(text: str, status: str) -> str:
    cleaned = text
    for kw in STATUS_KEYWORDS.get(status, ()):
        cleaned = re.sub(re.escape(kw), " ", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"[|]+", " ", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -–:|,\t")
    return cleaned


def extract_courses_from_pdf_bytes(pdf_bytes: bytes, max_pages: int = 40) -> PdfExtractionResult:
    if not pdf_bytes.startswith(b"%PDF-"):
        raise ValueError("INVALID_PDF_MAGIC")

    doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        if doc.page_count == 0 or doc.page_count > max_pages:
            raise ValueError(f"INVALID_PAGE_COUNT:{doc.page_count}")

        pages_text: dict[int, str] = {}
        total_chars = 0
        for idx in range(doc.page_count):
            page_num = idx + 1
            txt = doc[idx].get_text("text") or ""
            pages_text[page_num] = txt
            total_chars += len(re.sub(r"\s+", "", txt))

        if total_chars < 25:
            return PdfExtractionResult(
                page_count=doc.page_count,
                is_scanned_without_text=True,
                pages_text=pages_text,
                courses=[],
            )

        candidates: list[ExtractedCourseCandidate] = []
        seen_keys: set[tuple[str, str]] = set()

        for page_num, page_text in pages_text.items():
            for raw_line in page_text.splitlines():
                line = raw_line.strip()
                if len(line) < 6:
                    continue
                m = COURSE_LINE_RE.match(line)
                if not m:
                    continue

                code = m.group("code").strip().upper()
                rest = m.group("rest").strip()
                status = _detect_status(rest)
                credits, rest_wo_credits = _extract_credits(rest)
                title = _clean_title(rest_wo_credits, status)
                if len(title) < 2:
                    continue

                dedup_key = (normalize_course_code(code), normalize_text(title))
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)

                verified = verify_snippet_in_page(line, page_text)
                confidence = Decimal("0.920") if (credits is not None and status != "unknown") else Decimal("0.780")

                candidates.append(
                    ExtractedCourseCandidate(
                        raw_code=code,
                        raw_title=title,
                        raw_credits=credits,
                        raw_status=status,
                        source_page=page_num,
                        source_snippet=line,
                        snippet_verified_in_pdf=verified,
                        extraction_confidence=confidence,
                    )
                )

        return PdfExtractionResult(
            page_count=doc.page_count,
            is_scanned_without_text=False,
            pages_text=pages_text,
            courses=candidates,
        )
    finally:
        doc.close()
