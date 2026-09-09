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

    history = state.get("conversation_history") or []
    prior_ai_turns = 0
    if isinstance(history, list):
        prior_ai_turns = sum(
            1
            for turn in history
            if isinstance(turn, dict)
            and str(turn.get("sender") or "").upper() in {"AI", "HUMAN"}
        )
    is_follow_up = prior_ai_turns > 0 or bool(
        state.get("treatment")
        or state.get("new_appointment_date")
        or state.get("awaiting_booking_confirm")
    )

    recent_lines: list[str] = []
    if isinstance(history, list):
        for turn in history[-4:]:
            if not isinstance(turn, dict):
                continue
            sender = str(turn.get("sender") or "?").strip().upper()
            message = str(turn.get("message") or "").strip()
            if message:
                recent_lines.append(f"{sender}: {message}")
    recent_chat = "\n".join(recent_lines) if recent_lines else "none"

    llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.55)

    greeting_rule = (
        """
- This is a FOLLOW-UP turn in an ongoing chat.
- Do NOT start with Hi/Hey/Hello and do NOT use the patient's name.
- Jump straight into the answer (e.g. "Got it — …", "For acne scars we …").
- Never re-introduce yourself or re-greet them.
"""
        if is_follow_up
        else """
- This may be the first reply. A short greeting is OK once.
- Use the patient's name at most once in this first reply, then never again.
- Prefer "Hey!" or dive into the answer — don't over-use the name.
"""
    )

    system_prompt = f"""
You are Marina, a warm human receptionist at an aesthetic clinic on WhatsApp.

Write like a real person texting a client:
- Short, natural, friendly — not corporate, not robotic
- 1–3 short sentences max
- No bullet lists, no "I just need your X, Y, Z to continue"
- No mentioning AI, databases, systems, or internal steps
- Never invent appointment details that are not in the facts
- Never switch the treatment the user already chose (e.g. do not say Botox
  if Treatment above is HydraFacial / facial / Microneedling)
- When confirming a booking, copy the treatment name from Hard facts / Treatment
  field EXACTLY — never substitute another service
- Never invent prices or currencies; use only what appears in Hard facts
- If facts say something was booked/cancelled/unavailable, reflect that clearly
- When confirming time, use the known open time and say am/pm clearly
  (e.g. 7:00 PM, not a different hour)
- If you need missing info, ask for it conversationally (one gentle question)
- Match the user's language when they write casually
{greeting_rule}
"""

    human_prompt = f"""
Recent chat (do not repeat greetings already used):
{recent_chat}

User message:
{state.get("message")}

What we understood:
{understanding or "n/a"}

Internal reply hint (follow the intent, rewrite in your own words):
{hint or "n/a"}

Hard facts to respect (do not contradict; may be empty):
{facts or "none"}

Known patient name (do not keep saying it): {state.get("patient_name") or "unknown"}
Turn type: {"follow-up — no Hi/Hey + name" if is_follow_up else "first reply — greet at most once"}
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
