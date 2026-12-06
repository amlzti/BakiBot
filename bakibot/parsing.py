"""Turn user text and receipt text into structured spending entries."""
from __future__ import annotations

import re
from dataclasses import dataclass

MAKAN, MINYAK, LAIN = "makan", "minyak", "lain"
CATEGORIES = (MAKAN, MINYAK, LAIN)

CATEGORY_LABEL = {MAKAN: "🍛 Makan", MINYAK: "⛽ Minyak", LAIN: "📦 Lain"}

# Words a user may type before the amount.
_CATEGORY_WORDS = {
    "makan": MAKAN, "mkn": MAKAN, "food": MAKAN, "f": MAKAN, "minum": MAKAN,
    "minyak": MINYAK, "m": MINYAK, "fuel": MINYAK, "petrol": MINYAK, "isi": MINYAK,
    "lain": LAIN, "l": LAIN, "other": LAIN, "lain-lain": LAIN,
}

# Petrol stations and fuel apps seen on Malaysian payment screens.
FUEL_KEYWORDS = (
    "petronas", "shell", "petron", "caltex", "bhpetrol", "bhp ", "five star",
    "setel", "esso", "mesra",
)

_AMOUNT = r"(\d{1,6}(?:[.,]\d{1,2})?)"
_LOG_RE = re.compile(
    rf"^\s*(?:(?P<word>[a-z\-]+)\s+)?(?:rm\s*)?{_AMOUNT}\s*(?P<note>.*)$", re.I
)


@dataclass(frozen=True)
class LogEntry:
    amount: float
    category: str
    note: str = ""


def _to_amount(text: str) -> float:
    return round(float(text.replace(",", ".")), 2)


def parse_log(text: str) -> LogEntry | None:
    """Parse quick logs: '8', 'rm8.50', 'makan 12 nasi kandar', 'm 20', 'lain 15 buku'.

    A bare number is makan. Returns None if the text is not a log.
    """
    m = _LOG_RE.match(text.strip())
    if not m:
        return None
    word = (m.group("word") or "").lower()
    if word and word not in _CATEGORY_WORDS:
        return None
    amount = _to_amount(m.group(2))
    if amount <= 0:
        return None
    note = m.group("note").strip()
    category = _CATEGORY_WORDS[word] if word else guess_category(note)
    return LogEntry(amount, category, note)


def parse_amount(text: str) -> float | None:
    """Parse a plain amount like '12', 'RM12.50', '12,50'."""
    m = re.fullmatch(rf"\s*(?:rm\s*)?{_AMOUNT}\s*", text, re.I)
    if not m:
        return None
    value = _to_amount(m.group(1))
    return value if value > 0 else None


def guess_category(merchant: str) -> str:
    name = f" {merchant.lower()} "
    if any(k in name for k in FUEL_KEYWORDS):
        return MINYAK
    return MAKAN


# Receipt / payment screen text (from OCR) -------------------------------
