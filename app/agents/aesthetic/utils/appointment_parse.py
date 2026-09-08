"""Deterministic parsing helpers for appointment slots from chat text."""

from __future__ import annotations

import re
from datetime import datetime, time
from typing import Any, Mapping


_DATE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\b(20\d{2})[-/.](\d{1,2})[-/.](\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](20\d{2})\b"), "mdy"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{2})\b"), "mdy2"),
]

_TIME_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b"),
]

_TREATMENT_PATTERN = re.compile(
    r"\b("
    r"prp|botox|filler|fillers|hydrafacial|hydra\s*facial|"
    r"laser|microneedling|micro\s*needling|chemical\s*peel|"
    r"facial|coolsculpting|thread\s*lift|lip\s*filler|"
    r"skin\s*boost|mesotherapy"
    r")\b",
    re.IGNORECASE,
)

_NAME_LINE = re.compile(r"^[A-Za-z\u0600-\u06FF][A-Za-z\u0600-\u06FF .'-]{1,40}$")

_BOOKING_KEYWORDS = (
    "appointment",
    "book",
    "booking",
    "schedule",
    "reschedule",
    "treatment",
    "date",
    "time",
)


def normalize_date(value: str | None) -> str | None:
    """Return YYYY-MM-DD or None."""
    if not value:
        return None
    text = value.strip()
    if not text:
        return None

    try:
        return datetime.strptime(text[:10], "%Y-%m-%d").date().isoformat()
    except ValueError:
        pass

    for pattern, kind in _DATE_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        try:
            if kind == "ymd":
                year, month, day = map(int, match.groups())
            elif kind == "mdy":
                month, day, year = map(int, match.groups())
            else:
                month, day, year2 = map(int, match.groups())
                year = 2000 + year2
            return datetime(year, month, day).date().isoformat()
        except ValueError:
            continue
    return None


def normalize_time(value: str | None) -> str | None:
    """Return HH:MM (24-hour) or None."""
    if not value:
        return None
    text = value.strip()
    if not text:
        return None

    try:
        return datetime.strptime(text, "%H:%M").time().strftime("%H:%M")
    except ValueError:
        pass

    for pattern in _TIME_PATTERNS:
        match = pattern.search(text)
        if not match:
            continue
        groups = match.groups()
        try:
            if len(groups) == 3:
                hour = int(groups[0])
                minute = int(groups[1] or 0)
                meridiem = (groups[2] or "").lower().replace(".", "")
                if meridiem.startswith("p") and hour != 12:
                    hour += 12
                if meridiem.startswith("a") and hour == 12:
                    hour = 0
                return time(hour, minute).strftime("%H:%M")
            hour = int(groups[0])
            minute = int(groups[1])
            return time(hour, minute).strftime("%H:%M")
        except ValueError:
            continue
    return None


def extract_date_time_from_text(message: str) -> tuple[str | None, str | None]:
    """Pull the first date and time found anywhere in the message."""
    return normalize_date(message), normalize_time(message)


def extract_treatment(message: str | None) -> str | None:
    if not message:
        return None
    match = _TREATMENT_PATTERN.search(message)
    if not match:
        return None
    raw = re.sub(r"\s+", " ", match.group(1)).strip()
    return raw.title() if raw.lower() != "prp" else "PRP"


def extract_patient_name(message: str | None) -> str | None:
    """Best-effort name from a short reply or first non-slot line."""
    if not message:
        return None
    lines = [ln.strip() for ln in message.replace(",", "\n").splitlines() if ln.strip()]
    for line in lines:
        lower = line.lower()
        if normalize_date(line) or normalize_time(line):
            continue
        if extract_treatment(line):
            continue
        if any(k in lower for k in ("appointment", "treatment", "date", "time", "book")):
            continue
        if _NAME_LINE.match(line) and len(line.split()) <= 4:
            return line.strip()
    return None


def has_date_or_time(message: str | None) -> bool:
    text = (message or "").strip()
    if not text:
        return False
    return bool(normalize_date(text) or normalize_time(text))


def looks_like_slot_message(message: str | None) -> bool:
    """True when the message is mostly providing booking details."""
    text = (message or "").strip()
    if not text:
        return False
    if has_date_or_time(text):
        return True
    if extract_treatment(text) and len(text.split()) <= 6:
        return True
    if extract_patient_name(text) and len(text.split()) <= 4:
        return True
    lower = text.lower()
    return any(k in lower for k in _BOOKING_KEYWORDS)


def booking_in_progress(state: Mapping[str, Any]) -> bool:
    """True when we already collected partial booking slots this thread."""
    return any(
        state.get(key)
        for key in (
            "patient_name",
            "treatment",
            "new_appointment_date",
            "new_appointment_time",
            "current_appointment_date",
            "current_appointment_time",
        )
    )
