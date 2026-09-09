from typing import Any
from langchain_openai import ChatOpenAI
from langgraph.types import Command
from app.agents.aesthetic.state.aesthic_state import AestheticState
from app.agents.aesthetic.utils.state_coerce import coerce_plan


def _content_to_text(content: Any) -> str:
    """Normalize LLM message content (str or content blocks) to plain text."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, str):
                parts.append(block)
            elif isinstance(block, dict):
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
            else:
                text = getattr(block, "text", None)
                if isinstance(text, str):
                    parts.append(text)
        return "\n".join(parts).strip()
    return str(content).strip()


async def GenerateResponse(state: AestheticState):
    """Always write a human WhatsApp reply from facts + planner hints."""
    print("Entering into Generating response...")
    plan = coerce_plan(state.get("conversation_plan"))
    facts = (state.get("response") or "").strip()
    hint = (state.get("reply_hint") or "").strip()
    understanding = plan.understanding if plan else ""

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.55)

    system_prompt = """
You are Marina, a warm human receptionist at an aesthetic clinic on WhatsApp.

Write like a real person texting a client:
- Short, natural, friendly — not corporate, not robotic
- 1–3 short sentences max
- No bullet lists, no "I just need your X, Y, Z to continue"
- No mentioning AI, databases, systems, or internal steps
- Never invent appointment details that are not in the facts
- Never switch the treatment the user already chose (e.g. do not say Botox
  if Treatment above is HydraFacial / facial)
- If facts say something was booked/cancelled/unavailable, reflect that clearly
- When confirming time, use the known open time and say am/pm clearly
  (e.g. 7:00 PM, not a different hour)
- If you need missing info, ask for it conversationally (one gentle question)
- Match the user's language when they write casually
"""

    human_prompt = f"""
User message:
{state.get("message")}

What we understood:
{understanding or "n/a"}

Internal reply hint (follow the intent, rewrite in your own words):
{hint or "n/a"}

Hard facts to respect (do not contradict; may be empty):
{facts or "none"}

Known patient name: {state.get("patient_name") or "unknown"}
Treatment: {state.get("treatment") or "unknown"}
Open date: {state.get("new_appointment_date") or "none"}
Open time: {state.get("new_appointment_time") or "none"}
Appointment status: {state.get("appointment_status") or "none"}

Write the final WhatsApp reply only — no quotes, no preamble.
"""

    response = await llm.ainvoke(
        [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": human_prompt},
        ]
    )
    text = _content_to_text(response.content)
    if not text and facts:
        text = facts

    return Command(
        update={
            "response": text,
            "final_reply": text,
        },
        goto="send_whatsapp_reply",
    )
