"""A small screen for personal data in free text (report 16.1).

It flags rather than edits: flagged reports are held for a moderator. Patterns are
deliberately simple and tuned for Indian formats; false positives cost a review,
false negatives are caught by moderation and flags.
"""

import re

PATTERNS: dict[str, re.Pattern[str]] = {
    "phone_number": re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"),
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    # 12-digit identity numbers, optionally grouped 4-4-4
    "id_number": re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)"),
    # Indian vehicle registration, e.g. MH 31 AB 1234
    "vehicle_plate": re.compile(r"\b[A-Z]{2}[\s-]?\d{1,2}[\s-]?[A-Z]{1,3}[\s-]?\d{4}\b"),
}


def screen(text: str) -> list[str]:
    """Return the kinds of personal data found, never the matched text itself."""
    return sorted(kind for kind, pattern in PATTERNS.items() if pattern.search(text))
