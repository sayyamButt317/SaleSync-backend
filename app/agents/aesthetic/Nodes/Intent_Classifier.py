from __future__ import annotations
from typing import Any, cast
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.types import Command
from app.agents.aesthetic.state.aesthic_state import (
    AestheticState,
    ConversationPlan,
    Intent,
    IntentClassification,
)
from app.agents.aesthetic.utils.appointment_parse import (
    booking_in_progress,
    clear_open_booking_slots,
    is_short_affirmation,
)
from app.agents.aesthetic.utils.state_coerce import coerce_plan

PLAN_PROMPT = ChatPromptTemplate.from_messages(
    [
        (
            "system",
            """
You are the planning brain for an aesthetic clinic WhatsApp receptionist.

Read the user's latest message in context and decide what they mean and
what the agent should do next. Do NOT rely on fixed keywords — interpret
natural language, including short, messy, or informal WhatsApp style.

Conversation memory (known so far):
{booking_context}

Recent chat (oldest → newest):
{recent_chat}

Recent appointment status: {appointment_status}

Your job:
1) understanding — one sentence on what the user wants right now
2) intent — pick the best route intent
3) reset_open_booking — true when they want a SEPARATE new booking that
   must not reuse an earlier open date/time (another person, another slot,
   booking again after one was already confirmed). For "another day/time"
   after a conflict, set reset_open_booking=true but clear_treatment=false
   and clear_patient_name=false unless they clearly change those.
4) clear_patient_name / clear_treatment — true ONLY when those should be
   asked again (different person / different treatment). Never clear
   treatment just because the date changed.
5) next_step:
   - extract: message may contain (or continue) booking details → extract fields
   - clarify: intent unclear or need a natural follow-up question first
   - direct_reply: greetings, thanks, general chat, or info that needs a reply only
6) reply_hint — internal coaching for the reply writer (not shown raw to user)

Intents:
booking, consultation, request_appointment, reminder, reschedule, cancellation,
pricing, treatment, recommendation, objection, info, faq, review, complaint,
suggestion, other

Examples of mature judgment (not keyword matching):
- After offering to book HydraFacial / a treatment, user says "Yeah" /
  "Yes" / "Sure" / "Ok" → booking, is_continuing_booking=true,
  reset_open_booking=false, clear_treatment=false, next_step=extract
- After a booking was confirmed, "also for my friend" → booking,
  reset_open_booking=true, clear_patient_name=true, next_step=extract
- "not that day, another day" / "yeah 10/9/2026" after a taken slot →
  booking, reset_open_booking=true, clear_treatment=false,
  clear_patient_name=false, is_continuing_booking=true, next_step=extract
- "9/9/2026 7pm" while booking in progress → booking, reset=false,
  is_continuing_booking=true, next_step=extract
- "remind me about my appointment" / "what's my appointment?" → reminder,
  next_step=extract
- "I have acne and acne scars, what do you recommend?" → recommendation,
  next_step=extract
- "which treatment is best for pigmentation?" → recommendation
- "500 AED is too expensive" / "can you give a discount?" /
  "I'll ask my husband" / "I need to think about it" /
  "is there something cheaper?" / "I don't have time this week" → objection,
  next_step=extract
- "how much is Botox?" → pricing or treatment, next_step=extract
- "thanks!" → other, next_step=direct_reply

Be confident when meaning is clear. Use clarify only when truly unsure.
""",
        ),
        ("human", "{message}"),
    ]
)

_llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
PLANNER = PLAN_PROMPT | _llm.with_structured_output(ConversationPlan)

CONFIDENCE_THRESHOLD = 0.45
_BOOKING_FLOW = {
    Intent.BOOKING,
    Intent.CONSULTATION,
    Intent.RESCHEDULE,
    Intent.CANCELLATION,
}


def _recent_chat(state: AestheticState, limit: int = 6) -> str:
    history = state.get("conversation_history") or []
    if not isinstance(history, list) or not history:
        return "none"
    lines: list[str] = []
    for turn in history[-limit:]:
        if not isinstance(turn, dict):
            continue
        sender = str(turn.get("sender") or "?").strip().upper()
        message = str(turn.get("message") or "").strip()
        if message:
            lines.append(f"{sender}: {message}")
    return "\n".join(lines) if lines else "none"


def _booking_context(state: AestheticState) -> str:
    parts: list[str] = []
    for label, key in (
        ("patient_name", "patient_name"),
        ("treatment", "treatment"),
        ("open_date", "new_appointment_date"),
        ("open_time", "new_appointment_time"),
        ("last_booked_date", "current_appointment_date"),
        ("last_booked_time", "current_appointment_time"),
        ("phone", "phone_number"),
        ("awaiting_booking_confirm", "awaiting_booking_confirm"),
    ):
        value = state.get(key)
        if value:
            parts.append(f"{label}={value}")
    prev = coerce_plan(state.get("conversation_plan"))
    if prev is not None:
        parts.append(f"previous_intent={prev.intent.value}")
        parts.append(f"previous_understanding={prev.understanding}")
    return ", ".join(parts) if parts else "none"


def _slot_reset_from_plan(plan: ConversationPlan) -> dict[str, Any]:
    if not plan.reset_open_booking:
        return {}
    return clear_open_booking_slots(
        clear_patient=plan.clear_patient_name,
        clear_treatment=plan.clear_treatment,
    )


def _affirmation_continue_plan(state: AestheticState, message: str) -> ConversationPlan | None:
    """Force booking continuity for short yes/yeah after an offer or open booking."""
    if not is_short_affirmation(message):
        return None
    has_treatment = bool(str(state.get("treatment") or "").strip())
    awaiting = bool(state.get("awaiting_booking_confirm"))
    in_progress = booking_in_progress(state)
    if not (has_treatment or awaiting or in_progress):
        return None
    treatment = str(state.get("treatment") or "").strip() or "the discussed treatment"
    return ConversationPlan(
        understanding=(
            f"User confirmed they want to book {treatment}."
        ),
        intent=Intent.BOOKING,
        confidence=0.95,
        is_continuing_booking=True,
        reset_open_booking=False,
        clear_patient_name=False,
        clear_treatment=False,
        next_step="extract",
        reply_hint=(
            f"They said yes to booking {treatment}. Continue collecting "
            "any missing name/date/time — do not restart or change treatment."
        ),
    )


async def IntentClassifier(state: AestheticState) -> Command:
    """Plan the turn: understand → decide resets → route next step."""
    message = state["message"]
    print(f"Entering into Conversation Planner: {message}")

    forced = _affirmation_continue_plan(state, message)
    if forced is not None:
        plan = forced
        print(
            f"[ConversationPlanner] AFFIRMATION shortcut "
            f"intent={plan.intent.value} treatment={state.get('treatment')!r}"
        )
    else:
        plan = cast(
            ConversationPlan,
            await PLANNER.ainvoke(
                {
                    "message": message,
                    "booking_context": _booking_context(state),
                    "recent_chat": _recent_chat(state),
                    "appointment_status": state.get("appointment_status") or "none",
                }
            ),
        )
        plan = coerce_plan(plan) or plan

    # Never wipe treatment just because the date/time is changing.
    if plan.reset_open_booking and plan.clear_treatment and not (
        "different treatment" in (plan.understanding or "").lower()
        or "another treatment" in (plan.understanding or "").lower()
        or "instead of" in (plan.understanding or "").lower()
    ):
        plan = plan.model_copy(update={"clear_treatment": False})

    print(
        f"[ConversationPlanner] understanding={plan.understanding!r} "
        f"intent={plan.intent.value} next={plan.next_step} "
        f"reset={plan.reset_open_booking} conf={plan.confidence}"
    )

    classification = IntentClassification(
        intent=plan.intent,
        confidence=plan.confidence,
    )

    # Promote continuing booking before any short-circuit paths.
    if (
        classification.intent == Intent.OTHER
        and (plan.is_continuing_booking or booking_in_progress(state))
    ) or (
        classification.intent
        in {Intent.TREATMENT, Intent.PRICING, Intent.INFO, Intent.FAQ}
        and plan.is_continuing_booking
        and booking_in_progress(state)
    ):
        classification = IntentClassification(
            intent=Intent.BOOKING,
            confidence=max(plan.confidence, 0.85),
        )
        plan = plan.model_copy(
            update={
                "intent": Intent.BOOKING,
                "is_continuing_booking": True,
                "next_step": "extract"
                if plan.next_step == "direct_reply"
                else plan.next_step,
            }
        )

    slot_reset = _slot_reset_from_plan(plan)
    base_update: dict[str, Any] = {
        "classification": classification,
        "conversation_plan": plan,
        "reply_hint": plan.reply_hint,
        **slot_reset,
    }
    if classification.intent == Intent.BOOKING and state.get("awaiting_booking_confirm"):
        base_update["awaiting_booking_confirm"] = False

    if plan.next_step == "clarify" or plan.confidence < CONFIDENCE_THRESHOLD:
        if classification.intent in _BOOKING_FLOW or plan.is_continuing_booking:
            return Command(
                update=base_update,
                goto="appointment_details_extractor",
            )
        return Command(
            update={
                **base_update,
                "reply_hint": plan.reply_hint
                or (
                    "Politely ask the user to clarify what they need — "
                    "booking, reschedule, cancel, or information."
                ),
                "response": "",
            },
            goto="generate_response",
        )

    if plan.next_step == "direct_reply" and classification.intent not in _BOOKING_FLOW:
        return Command(
            update={
                **base_update,
                "reply_hint": plan.reply_hint
                or plan.understanding
                or "Reply helpfully to the user.",
                "response": "",
            },
            goto="generate_response",
        )

    return Command(
        update=base_update,
        goto="appointment_details_extractor",
    )
