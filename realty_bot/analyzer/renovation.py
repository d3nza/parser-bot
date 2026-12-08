"""Heuristic renovation-quality scoring from listing description."""
from __future__ import annotations

import re

# (regex, score delta, label)
_RULES: list[tuple[re.Pattern[str], int, str]] = [
    (re.compile(r"\b(евроремонт|евро\W*ремонт)\b", re.I), +2, "евроремонт"),
    (re.compile(r"\b(дизайнерск\w*|авторск\w* проект)\b", re.I), +2, "дизайнерский ремонт"),
    (re.compile(r"\b(новый|свежий)\W*ремонт\b", re.I), +1, "свежий ремонт"),
    (re.compile(r"\b(после ремонта|сделан ремонт)\b", re.I), +1, "после ремонта"),
    (re.compile(r"\bкосметическ\w*\b", re.I), 0, "косметический"),
    (re.compile(r"\bтребует ремонта\b", re.I), -3, "требует ремонта"),
    (re.compile(r"\bбез ремонта\b", re.I), -3, "без ремонта"),
    (re.compile(r"\b(убит\w*|плохое состояни\w*)\b", re.I), -2, "плохое состояние"),
    (re.compile(r"\bхорошее состояние\b", re.I), +1, "хорошее состояние"),
    (re.compile(r"\bотличное состояние\b", re.I), +2, "отличное состояние"),
]


def score_renovation(text: str) -> tuple[int, str]:
    """Return (score 0..5, human summary).

    Score is computed as `clip(2 + sum(weights), 0, 5)`. 2 is the neutral baseline
    for ads that don't say anything specific about renovation.
    """
    if not text:
        return 2, "не указано"
    score = 2
    matched: list[str] = []
    for pattern, delta, label in _RULES:
        if pattern.search(text):
            score += delta
            matched.append(label)
    score = max(0, min(5, score))
    summary = ", ".join(dict.fromkeys(matched)) if matched else "не указано"
    return score, summary
