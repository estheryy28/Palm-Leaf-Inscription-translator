import re
import unicodedata

# Tamil Unicode block: U+0B80 to U+0BFF
# Also allow spaces, newlines, and common punctuation
TAMIL_UNICODE_PATTERN = re.compile(
    r"[^\u0B80-\u0BFF\u0020\u000A\u002E\u002C\u003A\u003B\u0021\u003F]"
)


def normalize_unicode(text: str) -> str:
    """Apply NFC Unicode normalization to fix broken Tamil codepoints."""
    return unicodedata.normalize("NFC", text)


def remove_extra_whitespace(text: str) -> str:
    """Collapse multiple horizontal spaces and tabs, preserving newlines."""
    lines = [re.sub(r"[ \t]+", " ", line).strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def remove_invalid_characters(text: str) -> str:
    """Remove characters outside Tamil Unicode block (preserves punctuation & spaces)."""
    return TAMIL_UNICODE_PATTERN.sub("", text)


def basic_spell_correction(text: str) -> str:
    """
    Rule-based Tamil spell correction.
    Can be extended with a Tamil NLP library (e.g., indic-nlp-library).
    """
    corrections = {
        "வனக்கம்": "வணக்கம்",
        # Add more known OCR error patterns here
    }
    for wrong, right in corrections.items():
        text = text.replace(wrong, right)
    return text


def postprocess_tamil(raw_text: str) -> str:
    """Full post-processing pipeline for raw OCR Tamil text."""
    text = normalize_unicode(raw_text)
    text = remove_extra_whitespace(text)
    text = remove_invalid_characters(text)
    text = basic_spell_correction(text)
    return text
