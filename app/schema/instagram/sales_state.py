"""Instagram e-commerce sales agent state (per MD §22–23)."""

from __future__ import annotations

from enum import Enum
from typing import NotRequired, Required, TypedDict


class InstagramIntent(str, Enum):
    PRODUCT_SEARCH = "product_search"
    PRODUCT_DETAILS = "product_details"
    PRODUCT_RECOMMENDATION = "product_recommendation"
    PRICE = "price"
    AVAILABILITY = "availability"
    ORDER = "order"
    ORDER_STATUS = "order_status"
    DELIVERY = "delivery"
    PAYMENT = "payment"
    FAQ = "faq"
    COMPLAINT = "complaint"
    HUMAN_HANDOFF = "human_handoff"
    OTHER = "other"


class LeadStatus(str, Enum):
    NEW_LEAD = "new_lead"
    INTERESTED = "interested"
    HIGH_INTENT = "high_intent"
    ORDER_READY = "order_ready"
    CUSTOMER = "customer"


class InstagramSalesState(TypedDict, total=False):
    message: Required[str]
    company_id: Required[str]
    instagram_user_id: Required[str]
    thread_id: Required[str]

    company_name: NotRequired[str | None]
    customer_id: NotRequired[str | None]
    customer_name: NotRequired[str | None]
    customer_username: NotRequired[str | None]
    customer_phone: NotRequired[str | None]

    language: NotRequired[str]
    intent: NotRequired[str | None]
    intent_confidence: NotRequired[float]

    product_query: NotRequired[str | None]
    category: NotRequired[str | None]
    max_price: NotRequired[float | None]
    min_price: NotRequired[float | None]
    occasion: NotRequired[str | None]
    style: NotRequired[str | None]

    selected_product_id: NotRequired[str | None]
    selected_product_name: NotRequired[str | None]
    selected_variant_id: NotRequired[str | None]
    selected_index: NotRequired[int | None]

    size: NotRequired[str | None]
    color: NotRequired[str | None]
    quantity: NotRequired[int | None]

    cart: NotRequired[list[dict]]
    order_id: NotRequired[str | None]
    order_pending_confirm: NotRequired[bool]

    shipping_city: NotRequired[str | None]
    shipping_address: NotRequired[str | None]
    payment_method: NotRequired[str | None]

    matched_products: NotRequired[list[dict]]
    availability: NotRequired[dict | None]
    order_facts: NotRequired[str | None]

    lead_status: NotRequired[str | None]
    human_handoff: NotRequired[bool]
    agent_paused: NotRequired[bool]

    reply_hint: NotRequired[str | None]
    response: NotRequired[str | None]
    final_reply: NotRequired[str | None]
    error: NotRequired[str | None]

    conversation_history: NotRequired[list]
    skip_instagram_send: NotRequired[bool]
    confirm_order: NotRequired[bool]
    awaiting_order_fields: NotRequired[list[str]]
