from __future__ import annotations
from typing import Any


DEFAULT_SALES_POLICY: dict[str, Any] = {
    "allow_discounts": False,
    "max_discount_percent": 0,
    "discount_message": (
        "We don't offer ad-hoc discounts, but package options or alternative "
        "treatments may provide better value."
    ),
    "offer_packages": True,
    "offer_cheaper_alternatives": True,
    "offer_consultation": True,
    "price_objection_reply": (
        "Acknowledge the concern. Mention package options or lower-priced "
        "catalog alternatives if available. Ask if they want to see options. "
        "Never invent a discount amount."
    ),
    "think_about_it_reply": (
        "Respect their pace. Briefly restate the value of the recommended "
        "treatment and offer to send options or book a no-pressure consult."
    ),
    "ask_partner_reply": (
        "Be supportive. Offer a short summary they can share (treatment + "
        "price from catalog only) and invite them back whenever ready."
    ),
    "unsure_treatment_reply": (
        "Empathize. Offer to recommend suitable treatments from the catalog "
        "or book a consultation to decide together."
    ),
    "no_time_reply": (
        "Acknowledge the busy schedule. Offer later dates/next week slots "
        "or a short consult, without pressure."
    ),
    "generic_objection_reply": (
        "Acknowledge the concern warmly and offer a helpful next step "
        "(options, consult, or booking) without inventing prices or discounts."
    ),
}


# Optional per-brand overrides (matched on company_name).
COMPANY_SALES_POLICIES: dict[str, dict[str, Any]] = {
    "Marina AI": {
        **DEFAULT_SALES_POLICY,
        "offer_packages": True,
        "allow_discounts": False,
    },
    "Aesthetica": {
        **DEFAULT_SALES_POLICY,
        "offer_packages": True,
        "allow_discounts": False,
    },
}


def get_sales_policy(company_name: str | None) -> dict[str, Any]:
    brand = (company_name or "").strip()
    if brand and brand in COMPANY_SALES_POLICIES:
        return dict(COMPANY_SALES_POLICIES[brand])
    return dict(DEFAULT_SALES_POLICY)
