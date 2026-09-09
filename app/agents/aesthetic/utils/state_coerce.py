"""Helpers to coerce checkpoint-restored aesthetic state values."""

from __future__ import annotations

from typing import Any

from app.agents.aesthetic.state.aesthic_state import Intent, IntentClassification


def coerce_classification(value: Any) -> IntentClassification | None:
    """Normalize classification from model instance or Redis/JSON dict."""
    if value is None:
        return None
    if isinstance(value, IntentClassification):
        return value
    if isinstance(value, dict):
        try:
            return IntentClassification.model_validate(value)
        except Exception:
            return None
    return None


def classification_intent(value: Any) -> Intent | None:
    parsed = coerce_classification(value)
    return parsed.intent if parsed is not None else None
