"""Helpers to coerce checkpoint-restored aesthetic state values."""

from __future__ import annotations

from typing import Any

from app.agents.aesthetic.state.aesthic_state import (
    ConversationPlan,
    Intent,
    IntentClassification,
)


def coerce_classification(value: Any) -> IntentClassification | None:
    """Normalize classification from model instance or Redis/JSON dict."""
    if value is None:
        return None
    if isinstance(value, IntentClassification):
        return value
    if isinstance(value, ConversationPlan):
        return IntentClassification(
            intent=value.intent,
            confidence=value.confidence,
        )
    if isinstance(value, dict):
        try:
            if "understanding" in value or "next_step" in value:
                plan = ConversationPlan.model_validate(value)
                return IntentClassification(
                    intent=plan.intent,
                    confidence=plan.confidence,
                )
            return IntentClassification.model_validate(value)
        except Exception:
            return None
    return None


def coerce_plan(value: Any) -> ConversationPlan | None:
    if value is None:
        return None
    if isinstance(value, ConversationPlan):
        return value
    if isinstance(value, dict):
        try:
            return ConversationPlan.model_validate(value)
        except Exception:
            return None
    return None


def classification_intent(value: Any) -> Intent | None:
    parsed = coerce_classification(value)
    return parsed.intent if parsed is not None else None
