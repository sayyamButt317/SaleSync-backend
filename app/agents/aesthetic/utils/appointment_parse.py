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


_AFFIRMATION = re.compile(
    r"^\s*(yeah|yes|yep|yup|yea|sure|ok|okay|alright|all right|"
    r"please|go ahead|book it|sounds good|that works|perfect|"
    r"haan|han|ji)\s*[!.]*\s*$",
    re.IGNORECASE,
)

_TREATMENT_ALIASES: dict[str, str] = {
    "facial": "HydraFacial",
    "facial treatment": "HydraFacial",
    "hydra facial": "HydraFacial",
    "hydrafacial": "HydraFacial",
    "micro needling": "Microneedling",
    "microneedling": "Microneedling",
    "chemical peel": "Chemical Peel",
}


def _has_explicit_meridiem(text: str) -> bool:
    return bool(
        re.search(r"\b(a\.?m\.?|p\.?m\.?)\b", text or "", re.IGNORECASE)
    )


def normalize_time(
    value: str | None,
    *,
    prior_time: str | None = None,
    source_text: str | None = None,
) -> str | None:
    """Return HH:MM (24-hour) or None.

    Bare times without am/pm inherit meridiem from prior_time when the
    clock face matches (e.g. prior 19:00 + "7:00" → 19:00). Otherwise
    clinic-style default: hours 1–7 without meridiem → PM.
    """
    if not value:
        return None
    text = value.strip()
    if not text:
        return None

    try:
        parsed = datetime.strptime(text, "%H:%M").time().strftime("%H:%M")
        # Already-normalized HH:MM from state — trust it.
        if re.fullmatch(r"\d{2}:\d{2}", text):
            return inherit_meridiem(
                parsed,
                prior_time=prior_time,
                source_text=source_text or text,
                already_normalized=True,
            )
    except ValueError:
        parsed = None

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
            bare = time(hour, minute).strftime("%H:%M")
            return inherit_meridiem(
                bare,
                prior_time=prior_time,
                source_text=source_text or text,
                already_normalized=False,
            )
        except ValueError:
            continue
    return parsed


def inherit_meridiem(
    candidate: str | None,
    *,
    prior_time: str | None = None,
    source_text: str | None = None,
    already_normalized: bool = False,
) -> str | None:
    """Adjust bare AM-looking times using prior PM context or clinic default."""
    if not candidate:
        return None
    if source_text and _has_explicit_meridiem(source_text):
        return candidate

    try:
        hour, minute = map(int, candidate.split(":"))
    except ValueError:
        return candidate

    # Normalized state values (HH:MM) with hour >= 12 are already PM.
    if already_normalized and hour >= 12:
        return candidate

    if prior_time:
        try:
            prior_h, prior_m = map(int, str(prior_time).split(":"))
            same_face = (hour % 12) == (prior_h % 12) and minute == prior_m
            if same_face and prior_h >= 12 and hour < 12:
                return time(hour + 12, minute).strftime("%H:%M")
            if same_face:
                return f"{prior_h:02d}:{prior_m:02d}"
        except ValueError:
            pass

    # Bare 1–7 o'clock without am/pm → assume evening (clinic hours).
    # Also applies when the LLM returned HH:MM for a bare user time.
    if 1 <= hour <= 7 and (
        not already_normalized
        or (source_text and not _has_explicit_meridiem(source_text))
    ):
        return time(hour + 12, minute).strftime("%H:%M")
    return candidate


def extract_date_time_from_text(
    message: str,
    *,
    prior_time: str | None = None,
) -> tuple[str | None, str | None]:
    """Pull the first date and time found anywhere in the message."""
    return normalize_date(message), normalize_time(
        message, prior_time=prior_time, source_text=message
    )


def extract_treatment(message: str | None) -> str | None:
    if not message:
        return None
    lowered = message.lower()
    for alias, canonical in _TREATMENT_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", lowered):
            return canonical
    match = _TREATMENT_PATTERN.search(message)
    if not match:
        return None
    raw = re.sub(r"\s+", " ", match.group(1)).strip()
    key = raw.lower()
    if key in _TREATMENT_ALIASES:
        return _TREATMENT_ALIASES[key]
    return raw.title() if key != "prp" else "PRP"


def is_short_affirmation(message: str | None) -> bool:
    text = (message or "").strip()
    if not text or len(text) > 40:
        return False
    return bool(_AFFIRMATION.match(text))


def extract_patient_name(message: str | None) -> str | None:
    """Best-effort name from a short reply or first non-slot line."""
    if not message:
        return None
    lines = [ln.strip() for ln in message.replace(",", "\n").splitlines() if ln.strip()]
    for line in lines:
        if normalize_date(line) or normalize_time(line):
            continue
        if extract_treatment(line):
            continue
        if _NAME_LINE.match(line) and len(line.split()) <= 4:
            return line.strip()
    return None


def has_date_or_time(message: str | None) -> bool:
    text = (message or "").strip()
    if not text:
        return False
    return bool(normalize_date(text) or normalize_time(text))


def booking_in_progress(state: Mapping[str, Any]) -> bool:
    """True when open booking slots are partially filled this thread."""
    return any(
        state.get(key)
        for key in (
            "patient_name",
            "treatment",
            "new_appointment_date",
            "new_appointment_time",
        )
    )


def clear_open_booking_slots(
    *,
    clear_patient: bool = False,
    clear_treatment: bool = False,
) -> dict[str, Any]:
    """State patch that drops open booking fields so a new booking can start.

    Uses empty strings (not None) so LangGraph/Redis checkpoint overwrites
    previously stored values instead of leaving them untouched.
    """
    update: dict[str, Any] = {
        "new_appointment_date": "",
        "new_appointment_time": "",
        "appointment": None,
        "appointment_status": "",
    }
    if clear_patient:
        update["patient_name"] = ""
    if clear_treatment:
        update["treatment"] = ""
    return update
