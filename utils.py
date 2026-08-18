"""Utility helpers for DOCX to WordPress CSV conversion."""

from __future__ import annotations

import re
from html import escape

from bs4 import BeautifulSoup


QUESTION_STARTERS = ("what", "why", "how", "when", "where", "can", "is", "are")
FAQ_SECTION_TITLES = {
    "faq",
    "faqs",
    "frequently asked question",
    "frequently asked questions",
}
FAQ_QUESTION_RE = re.compile(r"^q\s*[:.-]\s*", re.IGNORECASE)
FAQ_ANSWER_RE = re.compile(r"^a\s*[:.-]\s*", re.IGNORECASE)
METADATA_LABELS = {
    "page url": "page_url",
    "page slug": "page_url",
    "url": "page_url",
    "meta title": "meta_title",
    "seo title": "meta_title",
    "title tag": "meta_title",
    "meta description": "meta_description",
    "seo description": "meta_description",
}

METADATA_BLOCK_RE = re.compile(
    r"(?:^|\s)(page\s+url|page\s+slug|url|meta\s+title|seo\s+title|title\s+tag|"
    r"meta\s+description|seo\s+description)\s*:\s*(.*?)"
    r"(?=\s+(?:page\s+url|page\s+slug|url|meta\s+title|seo\s+title|title\s+tag|"
    r"meta\s+description|seo\s+description)\s*:|$)",
    re.IGNORECASE | re.DOTALL,
)


def clean_whitespace(value: str) -> str:
    """Collapse repeated whitespace and trim the result."""
    return re.sub(r"\s+", " ", value or "").strip()


def create_slug(title: str) -> str:
    """Create an SEO-friendly WordPress slug from a post title."""
    normalized = clean_whitespace(title).lower()
    normalized = re.sub(r"[^a-z0-9\s-]", "", normalized)
    normalized = re.sub(r"[\s_-]+", "-", normalized)
    return normalized.strip("-")


def is_question(text: str) -> bool:
    """Return True when text should be treated as an FAQ/question heading."""
    cleaned = clean_whitespace(text)
    if not cleaned:
        return False

    if is_faq_question_label(cleaned):
        return True

    lowered = cleaned.lower()
    first_word = lowered.split(" ", 1)[0].rstrip("?")
    return cleaned.endswith("?") or first_word in QUESTION_STARTERS


def is_faq_question_label(text: str) -> bool:
    """Return True when text starts with a Q: style FAQ label."""
    return bool(FAQ_QUESTION_RE.match(clean_whitespace(text)))


def is_faq_answer_label(text: str) -> bool:
    """Return True when text starts with an A: style FAQ label."""
    return bool(FAQ_ANSWER_RE.match(clean_whitespace(text)))


def is_faq_section_title(text: str) -> bool:
    """Return True for common FAQ section titles."""
    cleaned = clean_whitespace(text).lower().strip(":")
    return cleaned in FAQ_SECTION_TITLES


def strip_faq_label(text: str) -> str:
    """Remove a leading Q: or A: FAQ label from text."""
    cleaned = clean_whitespace(text)
    cleaned = FAQ_QUESTION_RE.sub("", cleaned, count=1)
    cleaned = FAQ_ANSWER_RE.sub("", cleaned, count=1)
    return clean_whitespace(cleaned)


def parse_metadata_line(text: str) -> tuple[str, str] | None:
    """Parse a DOCX metadata line such as 'Meta Title: Example'."""
    cleaned = clean_whitespace(text)
    lowered = cleaned.lower()

    for label, field in METADATA_LABELS.items():
        if lowered == label or lowered == f"{label}:":
            return field, ""

        for separator in (":", " - ", ". "):
            prefix = f"{label}{separator}"
            if lowered.startswith(prefix):
                return field, clean_whitespace(cleaned[len(prefix) :])

    return None


def parse_metadata_block(text: str) -> dict[str, str]:
    """Parse one paragraph containing multiple labeled metadata fields."""
    fields: dict[str, str] = {}
    for match in METADATA_BLOCK_RE.finditer(text or ""):
        label = clean_whitespace(match.group(1)).lower()
        field = METADATA_LABELS[label]
        fields[field] = clean_whitespace(match.group(2))
    return fields


def truncate_words(text: str, max_chars: int) -> str:
    """Trim text to max_chars without cutting through the middle of a word."""
    cleaned = clean_whitespace(text)
    if len(cleaned) <= max_chars:
        return cleaned

    truncated = cleaned[: max_chars + 1].rsplit(" ", 1)[0].strip()
    return truncated or cleaned[:max_chars].strip()


def html_text(html: str) -> str:
    """Convert HTML into plain text for metadata generation."""
    soup = BeautifulSoup(html or "", "html.parser")
    return clean_whitespace(soup.get_text(" "))


def paragraph_html(text: str) -> str:
    """Wrap text in an escaped paragraph tag."""
    return f"<p>{escape(clean_whitespace(text))}</p>"


def heading_html(text: str, level: int) -> str:
    """Wrap text in an escaped heading tag."""
    if level not in {2, 3}:
        raise ValueError("Only H2 and H3 headings are supported.")
    cleaned = clean_whitespace(text)
    return f"<h{level}>{escape(cleaned)}</h{level}>"
