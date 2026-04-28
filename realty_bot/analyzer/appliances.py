"""Detects which household appliances are mentioned in the listing description."""
from __future__ import annotations

import re

# label -> regex
_APPLIANCES: dict[str, re.Pattern[str]] = {
    "холодильник": re.compile(r"\bхолодильн\w*\b", re.I),
    "плита": re.compile(r"\b(плита|варочная|варочной|индукцион\w*)\b", re.I),
    "духовка": re.compile(r"\b(духов\w*|духовой шкаф)\b", re.I),
    "стиральная машина": re.compile(r"\b(стиральн\w*\s+машин\w*|стир\.\s*маш\.)\b", re.I),
    "посудомоечная машина": re.compile(r"\b(посудомо\w*|посудомойк\w*|пмм)\b", re.I),
    "микроволновка": re.compile(r"\b(микровол\w*|свч)\b", re.I),
    "кондиционер": re.compile(r"\b(кондиционер\w*|сплит\W*систем\w*|сплит)\b", re.I),
    "телевизор": re.compile(r"\b(телевизор\w*|тв)\b", re.I),
    "интернет": re.compile(r"\b(wi[\W_]*fi|интернет\w*)\b", re.I),
}

REQUIRED_FOR_DAILY = ("холодильник", "плита", "стиральная машина")


def detect(text: str) -> tuple[list[str], list[str]]:
    """Return (present, missing_required)."""
    if not text:
        return [], list(REQUIRED_FOR_DAILY)
    present: list[str] = []
    for label, pattern in _APPLIANCES.items():
        if pattern.search(text):
            present.append(label)
    missing = [a for a in REQUIRED_FOR_DAILY if a not in present]
    return present, missing
