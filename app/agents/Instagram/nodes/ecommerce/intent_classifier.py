"""LLM intent + slot extraction for Instagram sales DMs."""

from __future__ import annotations

from typing import cast

from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command
from pydantic import BaseModel, Field

from app.schema.instagram.sales_state import InstagramIntent, InstagramSalesState


class SalesPlan(BaseModel):
    understanding: str = Field(description="One sentence on what the user wants.")
    intent: InstagramIntent
    confidence: float = Field(ge=0, le=1)
    product_query: str | None = None
    category: str | None = None
    color: str | None = None
    size: str | None = None
    max_price: float | None = None
    min_price: float | None = None
    occasion: str | None = None
    style: str | None = None
    selected_index: int | None = Field(
        default=None,
        description="1-based index if user picks from a prior list, e.g. 'number 2'.",
    )
    quantity: int | None = None
    customer_name: str | None = None
    customer_phone: str | None = None
    shipping_city: str | None = None
    shipping_address: str | None = None
    payment_method: str | None = None
    order_confirmed: bool = Field(
        default=False,
        description="True if user explicitly confirms placing the order.",
    )
    wants_human: bool = False
    reply_hint: str | None = None


PLAN_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You plan turns for an Instagram fashion e-commerce sales agent in Pakistan (PKR).

Known context:
{context}

Recent chat:
{recent_chat}

Classify intent and extract slots from the latest message only.
Never invent product names or prices — only extract what the user said.

Intents: product_search, product_details, product_recommendation, price,
availability, order, order_status, delivery, payment, faq, complaint,
human_handoff, other

Rules:
- "show me black dresses under 8k" → product_search (category/color/max_price)
- "I need something for a wedding" → product_recommendation
- "how much is this?" / price questions → price (or product_details)
- "is medium available?" → availability
- "I want it" / "I'll take number 2" → order (set selected_index if numbered)
- "yes" / "confirm" / "place it" after an order summary → order + order_confirmed=true
- "talk to a human" / angry complaint → human_handoff or complaint
- Keep continuing an open order if context shows missing shipping fields
""",
        ),
        ("human", "{message}"),
    ]
)

_planner = PLAN_PROMPT | ChatOpenAI(
    model="gpt-4o-mini", temperature=0
).with_structured_output(SalesPlan)


def _context(state: InstagramSalesState) -> str:
    parts = []
    for key in (
        "customer_name",
        "selected_product_id",
        "selected_product_name",
        "size",
        "color",
        "quantity",
        "shipping_city",
        "shipping_address",
        "payment_method",
        "order_pending_confirm",
        "lead_status",
    ):
        val = state.get(key)
        if val not in (None, "", [], False):
            parts.append(f"{key}={val}")
    matched = state.get("matched_products") or []
    if matched:
        names = [
            f"{i+1}:{p.get('name')}" for i, p in enumerate(matched[:5]) if isinstance(p, dict)
        ]
        parts.append("matched=" + ", ".join(names))
    return ", ".join(parts) if parts else "none"


def _recent(state: InstagramSalesState) -> str:
    history = state.get("conversation_history") or []
    lines = []
    for turn in history[-6:]:
        if not isinstance(turn, dict):
            continue
        msg = str(turn.get("message") or "").strip()
        if msg:
            lines.append(f"{turn.get('sender')}: {msg}")
    return "\n".join(lines) if lines else "none"


async def intent_classifier(state: InstagramSalesState) -> Command:
    message = str(state.get("message") or "")
    plan = cast(
        SalesPlan,
        await _planner.ainvoke(
            {
                "message": message,
                "context": _context(state),
                "recent_chat": _recent(state),
            }
        ),
    )

    update: dict = {
        "intent": plan.intent.value,
        "intent_confidence": plan.confidence,
        "reply_hint": plan.reply_hint or plan.understanding,
    }
    for key, value in (
        ("product_query", plan.product_query or message),
        ("category", plan.category),
        ("color", plan.color),
        ("size", plan.size),
        ("max_price", plan.max_price),
        ("min_price", plan.min_price),
        ("occasion", plan.occasion),
        ("style", plan.style),
        ("selected_index", plan.selected_index),
        ("quantity", plan.quantity or state.get("quantity") or 1),
        ("customer_name", plan.customer_name),
        ("customer_phone", plan.customer_phone),
        ("shipping_city", plan.shipping_city),
        ("shipping_address", plan.shipping_address),
        ("payment_method", plan.payment_method),
    ):
        if value not in (None, ""):
            update[key] = value

    if plan.wants_human or plan.intent == InstagramIntent.HUMAN_HANDOFF:
        update["intent"] = InstagramIntent.HUMAN_HANDOFF.value

    if plan.order_confirmed:
        update["confirm_order"] = True
        update["intent"] = InstagramIntent.ORDER.value

    # Resolve numbered selection against matched products
    idx = plan.selected_index or state.get("selected_index")
    matched = state.get("matched_products") or []
    if idx and matched and 1 <= int(idx) <= len(matched):
        chosen = matched[int(idx) - 1]
        update["selected_product_id"] = chosen.get("id")
        update["selected_product_name"] = chosen.get("name")
        update["selected_index"] = int(idx)

    print(
        f"[ig_intent] intent={update.get('intent')} "
        f"conf={plan.confidence} understanding={plan.understanding!r}"
    )
    return Command(update=update, goto="sales_router")
