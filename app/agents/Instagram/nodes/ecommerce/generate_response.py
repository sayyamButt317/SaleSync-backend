from __future__ import annotations
from typing import Any
from langchain_openai import ChatOpenAI
from langgraph.types import Command
from app.schema.instagram.sales_state import InstagramSalesState


def _content_to_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
        return "\n".join(parts).strip()
    return str(content).strip()


async def generate_response(state: InstagramSalesState) -> Command:
    if state.get("agent_paused") and not state.get("reply_hint"):
        return Command(update={"final_reply": ""}, goto="save_outbound")

    facts = (state.get("response") or "").strip()
    hint = (state.get("reply_hint") or "").strip()
    history = state.get("conversation_history") or []
    prior_ai = sum(
        1
        for t in history
        if isinstance(t, dict) and str(t.get("sender") or "").upper() in {"AI", "HUMAN"}
    )
    follow_up = prior_ai > 0

    greeting_rule = (
        "Follow-up turn: do NOT start with Hi/Hey + name. Answer directly."
        if follow_up
        else "First reply: short greeting OK once; don't overuse the name."
    )

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.5)
    system = f"""
You are a friendly Instagram DM sales assistant for a fashion store in Pakistan.
Currency is PKR unless facts say otherwise.

Rules:
- Short WhatsApp/Instagram style (1–3 sentences, or a compact numbered list for products)
- NEVER invent products, prices, stock, discounts, or order IDs
- Only use Hard facts when stating product/order details
- If facts are empty, ask a clarifying question
- {greeting_rule}
"""
    human = f"""
User message: {state.get('message')}
Intent: {state.get('intent')}
Hint: {hint or 'n/a'}
Hard facts:
{facts or 'none'}
Customer name: {state.get('customer_name') or 'unknown'}
Selected product: {state.get('selected_product_name') or 'none'}

Write the Instagram reply only.
"""
    response = await llm.ainvoke(
        [{"role": "system", "content": system}, {"role": "user", "content": human}]
    )
    text = _content_to_text(response.content)
    if not text and facts:
        text = facts
    return Command(
        update={"final_reply": text, "response": text},
        goto="save_outbound",
    )
